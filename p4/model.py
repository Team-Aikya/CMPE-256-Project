"""Trained multi-label visual disease classifier (P4-04).

Extracts fast CPU-friendly color (HSV + CIE-LAB global & center/border), HOG shape,
multi-scale morphological speckle/patch, edge/LBP texture, and baseline features,
then applies per-label binary scikit-learn classifiers with independent sigmoid outputs
(allowing a fish to fire multiple visual signs simultaneously).

Loads weights lazily from `p4/weights/model.joblib`. If weights are missing, raises
`FileNotFoundError` so `DiseaseClassifier` cleanly falls back to `BaselineClassifier`.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np

from core.labels import VISUAL_LABELS
from p4 import config as C
from p4.baseline import BaselineClassifier

DEFAULT_WEIGHTS_PATH: Path = Path(C.WEIGHTS_DIR) / "model.joblib"

_BASELINE = BaselineClassifier()


def _hog_64(gray64: np.ndarray) -> np.ndarray:
    """OpenCV 4/5-portable Dalal-Triggs HOG on a 64x64 grayscale image (324 dims).

    8x8 cells, 9 unsigned orientation bins [0, pi), L2-normalized over non-overlapping
    2x2 cell blocks (4x4 blocks x 4 cells x 9 bins = 576? wait: 4x4 blocks -> 4x4x36 = 576,
    or stride-2 2x2 blocks over 8x8 cells = 4x4x36 = 576 dims; fast and compact).
    """
    gx = cv2.Sobel(gray64, cv2.CV_32F, 1, 0, ksize=1)
    gy = cv2.Sobel(gray64, cv2.CV_32F, 0, 1, ksize=1)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = np.mod(np.arctan2(gy, gx), np.pi)  # [0, pi)
    bin_idx = np.clip((ang * (9.0 / np.pi)).astype(np.int32), 0, 8)

    # Accumulate 8x8 cell histograms -> (8, 8, 9)
    cells = np.zeros((8, 8, 9), dtype=np.float32)
    m_grid = mag.reshape(8, 8, 8, 8).transpose(0, 2, 1, 3)  # (cy, cx, 8, 8)
    b_grid = bin_idx.reshape(8, 8, 8, 8).transpose(0, 2, 1, 3)
    for k in range(9):
        cells[:, :, k] = (m_grid * (b_grid == k)).sum(axis=(2, 3))

    # Non-overlapping 2x2 cell blocks -> (4, 4, 36), L2-Hys normalized
    blocks = cells.reshape(4, 2, 4, 2, 9).transpose(0, 2, 1, 3, 4).reshape(16, 36)
    norms = np.sqrt((blocks * blocks).sum(axis=1, keepdims=True) + 1e-6)
    blocks = np.clip(blocks / norms, 0.0, 0.2)
    norms2 = np.sqrt((blocks * blocks).sum(axis=1, keepdims=True) + 1e-6)
    return (blocks / norms2).reshape(-1).astype(np.float32)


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


def _hist_1d(ch: np.ndarray, bins: int, rng: tuple[float, float]) -> np.ndarray:
    h, _ = np.histogram(ch, bins=bins, range=rng)
    s = float(h.sum())
    return (h.astype(np.float32) / s) if s > 0 else np.zeros(bins, dtype=np.float32)


def _lbp_hist_16(gray: np.ndarray) -> np.ndarray:
    """Fast 8-neighbor Local Binary Pattern condensed into a 16-bin normalized histogram."""
    g = gray.astype(np.int16)
    center = g[1:-1, 1:-1]
    code = np.zeros_like(center, dtype=np.uint8)
    offsets = [
        (-1, -1, 0), (-1, 0, 1), (-1, 1, 2), (0, 1, 3),
        (1, 1, 4), (1, 0, 5), (1, -1, 6), (0, -1, 7),
    ]
    h, w = g.shape
    for dy, dx, bit in offsets:
        neigh = g[1 + dy : h - 1 + dy, 1 + dx : w - 1 + dx]
        code |= ((neigh >= center).astype(np.uint8) << bit)
    # Bin 0..255 into 16 bins
    return _hist_1d(code, 16, (0, 256))


def _region_color_stats(img_3ch: np.ndarray) -> np.ndarray:
    """Mean, std, 10th, 50th, 90th percentiles per channel (15 floats)."""
    flat = img_3ch.reshape(-1, 3).astype(np.float32) / 255.0
    if flat.shape[0] == 0:
        return np.zeros(15, dtype=np.float32)
    mean = flat.mean(axis=0)
    std = flat.std(axis=0)
    q10, q50, q90 = np.percentile(flat, [10, 50, 90], axis=0)
    return np.concatenate([mean, std, q10, q50, q90]).astype(np.float32)


def extract_features(crop: Any) -> np.ndarray:
    """Extract a fixed-length float32 feature vector from a BGR fish crop."""
    bgr = _to_bgr_uint8(crop)
    if bgr is None:
        bgr = np.zeros((64, 64, 3), dtype=np.uint8)

    orig_h, orig_w = bgr.shape[:2]
    aspect = np.array(
        [
            float(orig_w) / max(float(orig_h), 1.0),
            math.log1p(orig_w) / 6.0,
            math.log1p(orig_h) / 6.0,
        ],
        dtype=np.float32,
    )

    img128 = cv2.resize(bgr, (128, 128), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(img128, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(img128, cv2.COLOR_BGR2LAB)
    gray128 = cv2.cvtColor(img128, cv2.COLOR_BGR2GRAY)

    # 1. Global HSV + LAB color histograms (76 dims)
    color_hists = np.concatenate(
        [
            _hist_1d(hsv[:, :, 0], 16, (0, 180)),
            _hist_1d(hsv[:, :, 1], 12, (0, 256)),
            _hist_1d(hsv[:, :, 2], 12, (0, 256)),
            _hist_1d(lab[:, :, 0], 12, (0, 256)),
            _hist_1d(lab[:, :, 1], 12, (0, 256)),
            _hist_1d(lab[:, :, 2], 12, (0, 256)),
        ]
    )

    # 2. Center (50%) vs outer border HSV + LAB statistics (60 dims)
    c_hsv = hsv[32:96, 32:96]
    c_lab = lab[32:96, 32:96]
    border_mask = np.ones((128, 128), dtype=bool)
    border_mask[32:96, 32:96] = False
    b_hsv = hsv[border_mask].reshape(-1, 1, 3)
    b_lab = lab[border_mask].reshape(-1, 1, 3)
    spatial_color = np.concatenate(
        [
            _region_color_stats(c_hsv),
            _region_color_stats(b_hsv),
            _region_color_stats(c_lab),
            _region_color_stats(b_lab),
        ]
    )

    # 3. Multi-scale bright speckle (top-hat) & solid cottony patch (opening) cues (24 dims)
    v_ch = hsv[:, :, 2]
    s_ch = hsv[:, :, 1]
    low_sat_bright_1 = ((s_ch <= 65) & (v_ch >= 195)).astype(np.uint8)
    low_sat_bright_2 = ((s_ch <= 90) & (v_ch >= 170)).astype(np.uint8)
    morph_feats: list[float] = []
    for k in (5, 9, 15):
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        tophat_v = cv2.morphologyEx(v_ch, cv2.MORPH_TOPHAT, kern)
        c_th = tophat_v[24:104, 24:104]
        morph_feats.extend(
            [
                float(c_th.mean()) / 255.0,
                float(c_th.std()) / 255.0,
                float((c_th >= 35).mean()),
                float((c_th >= 70).mean()),
            ]
        )
    for mask in (low_sat_bright_1, low_sat_bright_2):
        c_m = mask[24:104, 24:104]
        k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        k13 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
        op7 = cv2.morphologyEx(c_m, cv2.MORPH_OPEN, k7)
        op13 = cv2.morphologyEx(c_m, cv2.MORPH_OPEN, k13)
        speck = (c_m > 0) & (op7 == 0)
        morph_feats.extend(
            [
                float(c_m.mean()),
                float(op7.mean()),
                float(op13.mean()),
                float(speck.mean()),
                float(mask.mean()),
                float((mask[24:104, :24].mean() + mask[24:104, 104:].mean()) * 0.5),
            ]
        )

    # 4. Edge / Laplacian / Gradient & LBP texture features (32 dims)
    gx = cv2.Sobel(gray128, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray128, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy) / 255.0
    lap = np.abs(cv2.Laplacian(gray128, cv2.CV_32F, ksize=3)) / 255.0
    edges = cv2.Canny(gray128, 60, 150) > 0
    c_mag = mag[32:96, 32:96]
    b_mag = mag[border_mask]
    c_lap = lap[32:96, 32:96]
    b_lap = lap[border_mask]
    # Left/right outer strips (fin regions) edge density
    fin_edges_l = float(edges[:, :32].mean())
    fin_edges_r = float(edges[:, 96:].mean())
    center_edges = float(edges[32:96, 32:96].mean())
    grad_feats = np.array(
        [
            float(c_mag.mean()), float(c_mag.std()), float(np.percentile(c_mag, 90)),
            float(b_mag.mean()), float(b_mag.std()), float(np.percentile(b_mag, 90)),
            float(c_lap.mean()), float(c_lap.std()), float(np.percentile(c_lap, 90)),
            float(b_lap.mean()), float(b_lap.std()), float(np.percentile(b_lap, 90)),
            fin_edges_l, fin_edges_r, max(fin_edges_l, fin_edges_r), center_edges,
        ],
        dtype=np.float32,
    )
    lbp_center = _lbp_hist_16(gray128[24:104, 24:104])
    lbp_global = _lbp_hist_16(gray128)

    # 5. Portable HOG on 64x64 grayscale (576 dims)
    gray64 = cv2.resize(gray128, (64, 64), interpolation=cv2.INTER_AREA)
    hog_vec = _hog_64(gray64)

    # 6. Baseline domain scores (3 dims)
    base_probs = _BASELINE.predict(bgr)
    base_vec = np.array([base_probs[l] for l in VISUAL_LABELS], dtype=np.float32)

    feat = np.concatenate(
        [
            aspect,
            color_hists,
            spatial_color,
            np.array(morph_feats, dtype=np.float32),
            grad_feats,
            lbp_center,
            lbp_global,
            hog_vec,
            base_vec,
        ]
    ).astype(np.float32)
    return np.nan_to_num(feat, nan=0.0, posinf=0.0, neginf=0.0)


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        z = math.exp(-min(x, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -60.0))
    return z / (1.0 + z)


def _prob_with_bias(raw_prob: float, logit_bias: float) -> float:
    p = min(max(float(raw_prob), 1e-6), 1.0 - 1e-6)
    logit = math.log(p / (1.0 - p)) + float(logit_bias)
    return _sigmoid(logit)


class ModelClassifier:
    """Lazy-loading multi-label scikit-learn visual disease classifier."""

    def __init__(self, weights_path: str | Path | None = None) -> None:
        self.weights_path: Path = (
            Path(weights_path) if weights_path is not None else DEFAULT_WEIGHTS_PATH
        )
        self._bundle: dict[str, Any] | None = None

    def ensure_loaded(self) -> dict[str, Any]:
        if self._bundle is not None:
            return self._bundle
        if not self.weights_path.is_file():
            raise FileNotFoundError(
                f"P4 trained weights not found at '{self.weights_path}'. "
                "Run `python -m p4.train` or see p4/weights.md."
            )
        bundle = joblib.load(self.weights_path)
        if not isinstance(bundle, dict) or "models" not in bundle:
            raise ValueError(f"Invalid P4 weights format at '{self.weights_path}'")
        self._bundle = bundle
        return self._bundle

    def predict(self, crop: Any) -> dict[str, float]:
        bundle = self.ensure_loaded()
        bgr = _to_bgr_uint8(crop)
        if bgr is None or float(bgr.max()) < 10.0 or float(bgr.std()) < C.BASELINE_MIN_STD:
            return _zeros()

        feat = extract_features(bgr).reshape(1, -1)
        models: dict[str, Any] = bundle["models"]
        biases: dict[str, float] = bundle.get("logit_bias", {})

        out: dict[str, float] = {}
        for label in VISUAL_LABELS:
            clf = models.get(label)
            if clf is None:
                out[label] = 0.0
                continue
            raw_p = float(clf.predict_proba(feat)[0, 1])
            p = _prob_with_bias(raw_p, biases.get(label, 0.0))
            out[label] = min(max(p, 0.0), 1.0)
        return out

