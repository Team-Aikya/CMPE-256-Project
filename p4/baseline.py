"""Offline classical visual disease baseline (P4-03).

Uses simple interpretable image features without any trained weights:
- white_spots: density and count of small bright, low-saturation speckles on the fish body mask.
- fungus_patch: area ratio of the largest bright, low-saturation blob on the fish body mask.
- fin_damage: missing tail mass in the outer horizontal bands relative to core body mass.

Returns probabilities only for core.labels.VISUAL_LABELS (no "healthy" key; healthy = all low).
"""
from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from core.labels import VISUAL_LABELS
from p4 import config as C


def _zeros() -> dict[str, float]:
    return {label: 0.0 for label in VISUAL_LABELS}


def _to_bgr_uint8(crop: Any) -> np.ndarray | None:
    if crop is None or not isinstance(crop, np.ndarray) or crop.size == 0 or crop.ndim < 2:
        return None
    if crop.shape[0] < C.BASELINE_MIN_DIM or crop.shape[1] < C.BASELINE_MIN_DIM:
        return None
    arr = crop
    if arr.ndim == 2:
        arr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
    elif arr.ndim == 3 and arr.shape[2] == 4:
        arr = arr[:, :, :3]
    elif arr.ndim != 3 or arr.shape[2] != 3:
        return None
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    return arr


def _ellipse_body_mask(h: int, w: int) -> np.ndarray:
    yy, xx = np.ogrid[:h, :w]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    ry, rx = max(h * 0.42, 1.0), max(w * 0.42, 1.0)
    return (((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2) <= 1.0


def _segment_fish(bgr_u8: np.ndarray) -> tuple[np.ndarray, bool]:
    """Segment the target fish silhouette from the water background.

    Returns (fish_mask, bg_reliable). When the crop is very tight (no visible water border),
    falls back to a central ellipse mask and sets bg_reliable=False.
    """
    h, w = bgr_u8.shape[:2]
    bgr_f = bgr_u8.astype(np.float32)

    top_bg = np.median(bgr_f[0, :, :], axis=0)
    bot_bg = np.median(bgr_f[-1, :, :], axis=0)
    ramp = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    bg_est = (1.0 - ramp) * top_bg[None, :] + ramp * bot_bg[None, :]
    dist = np.linalg.norm(bgr_f - bg_est[:, None, :], axis=2)

    fg_raw = (dist > C.BASELINE_BG_DIST_THRESH).astype(np.uint8)
    fg_frac = float(fg_raw.mean())
    if fg_frac < C.BASELINE_MIN_FG_FRAC or fg_frac > C.BASELINE_MAX_FG_FRAC:
        return _ellipse_body_mask(h, w), False

    kernel = np.ones((3, 3), dtype=np.uint8)
    fg_closed = cv2.morphologyEx(fg_raw, cv2.MORPH_CLOSE, kernel)

    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(fg_closed, connectivity=8)
    if num_labels <= 1:
        return _ellipse_body_mask(h, w), False

    cy, cx = h / 2.0, w / 2.0
    center_lbl = int(labels[int(cy), int(cx)])
    if center_lbl > 0:
        best_lbl = center_lbl
    else:
        best_lbl = 1
        best_score = float("inf")
        for lbl in range(1, num_labels):
            area = int(stats[lbl, cv2.CC_STAT_AREA])
            if area < 8:
                continue
            dx = float(centroids[lbl][0]) - cx
            dy = float(centroids[lbl][1]) - cy
            d = (dx * dx + dy * dy) ** 0.5 / (area ** 0.25)
            if d < best_score:
                best_score = d
                best_lbl = lbl

    comp = (labels == best_lbl).astype(np.uint8)
    contours, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros((h, w), dtype=np.uint8)
    if contours:
        cv2.drawContours(filled, contours, -1, 1, thickness=-1)
    else:
        filled = comp
    return filled.astype(bool), True


class BaselineClassifier:
    """Offline heuristic classifier for visual fish disease signs."""

    def predict(self, crop: Any) -> dict[str, float]:
        bgr = _to_bgr_uint8(crop)
        if bgr is None:
            return _zeros()
        if float(bgr.max()) < 10.0 or float(bgr.std()) < C.BASELINE_MIN_STD:
            return _zeros()

        h, w = bgr.shape[:2]
        fish_mask, bg_reliable = _segment_fish(bgr)

        band = max(int(round(w * C.BASELINE_TAIL_BAND_FRAC)), 1)
        if bg_reliable and 2 * band < w:
            body_mask = np.zeros_like(fish_mask)
            body_mask[:, band : w - band] = fish_mask[:, band : w - band]
        else:
            body_mask = fish_mask

        body_area = int(body_mask.sum())
        if body_area < 16:
            return _zeros()

        # --- white_spots & fungus_patch: bright low-saturation pixels inside the body ---
        # Morphological opening isolates solid cottony patches (fungus_patch);
        # the top-hat residual isolates small speckles (white_spots), even if spots cluster.
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        bright_mask = body_mask & (sat <= C.BASELINE_BRIGHT_MAX_SAT) & (val >= C.BASELINE_BRIGHT_MIN_VAL)

        n_speckles = 0
        speckle_pixels = 0
        largest_blob_area = 0

        if bright_mask.any():
            bright_u8 = bright_mask.astype(np.uint8)
            k = max(int(C.BASELINE_PATCH_KERNEL), 3)
            patch_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
            patch_u8 = cv2.morphologyEx(bright_u8, cv2.MORPH_OPEN, patch_kernel)

            # Dilate detected solid patch slightly before subtracting so patch boundary fringe
            # does not produce spurious speckles around a fungus patch.
            patch_excl = cv2.dilate(patch_u8, np.ones((3, 3), dtype=np.uint8)) if patch_u8.any() else patch_u8
            speckle_u8 = (bright_u8 > 0) & (patch_excl == 0)

            if patch_u8.any():
                num_p, _, p_stats, _ = cv2.connectedComponentsWithStats(patch_u8, connectivity=8)
                for idx in range(1, num_p):
                    area = int(p_stats[idx, cv2.CC_STAT_AREA])
                    if area > largest_blob_area:
                        largest_blob_area = area

            if speckle_u8.any():
                num_s, _, s_stats, _ = cv2.connectedComponentsWithStats(
                    speckle_u8.astype(np.uint8), connectivity=4
                )
                n_speckles = num_s - 1
                speckle_pixels = int(speckle_u8.sum())

        speckle_density = speckle_pixels / float(body_area)
        if n_speckles >= 2:
            count_score = min(1.0, n_speckles / C.BASELINE_SPECKLE_COUNT_NORM)
            dens_score = min(1.0, speckle_density / C.BASELINE_SPECKLE_DENS_NORM)
            p_white = 0.5 * count_score + 0.5 * dens_score
        else:
            p_white = min(0.25, speckle_density / C.BASELINE_SPECKLE_DENS_NORM * 0.25)

        if largest_blob_area > 0:
            blob_ratio = largest_blob_area / float(body_area)
            p_fungus = float(
                np.clip((blob_ratio - C.BASELINE_FUNGUS_MIN_RATIO) / C.BASELINE_FUNGUS_SPAN, 0.0, 1.0)
            )
        else:
            p_fungus = 0.0

        # --- fin_damage: outer tail-band mass relative to core body mass ---
        if bg_reliable and 2 * band < w:
            left_mass = int(fish_mask[:, :band].sum())
            right_mass = int(fish_mask[:, w - band :].sum())
            tail_ratio = max(left_mass, right_mass) / float(body_area)
            p_fin = float(
                np.clip((C.BASELINE_TAIL_HIGH_RATIO - tail_ratio) / C.BASELINE_TAIL_SPAN, 0.0, 1.0)
            )
        else:
            p_fin = 0.0

        return {
            "white_spots": float(np.clip(p_white, 0.0, 1.0)),
            "fin_damage": float(np.clip(p_fin, 0.0, 1.0)),
            "fungus_patch": float(np.clip(p_fungus, 0.0, 1.0)),
        }
