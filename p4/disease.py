"""P4 registry stage: visual disease classifier (DiseaseClassifier).

Owner: P4. Crops fish tracks via core.video.crop_box in a single pass over frames,
classifies with ModelClassifier if weights exist else falls back to BaselineClassifier,
aggregates per (track_id, visual label), and saves best-crop snapshots under data/snapshots/.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from core import interfaces as I
from core import labels as L
from core import video
from core.schemas import Box, Clip, Finding, FishTrack, TrackSet
from p4 import config as C
from p4.baseline import BaselineClassifier


@dataclass
class _LabelStats:
    n_crops: int = 0
    n_pos: int = 0
    sum_pos_prob: float = 0.0
    t_start: float | None = None
    t_end: float | None = None
    best_prob: float = -1.0
    best_crop: Any = None

    def update(self, prob: float, t_sec: float, crop: Any) -> None:
        self.n_crops += 1
        if prob >= C.CROP_POSITIVE_THRESH:
            self.n_pos += 1
            self.sum_pos_prob += prob
            if self.t_start is None or t_sec < self.t_start:
                self.t_start = t_sec
            if self.t_end is None or t_sec > self.t_end:
                self.t_end = t_sec
        if prob > self.best_prob:
            self.best_prob = prob
            self.best_crop = crop


def _sample_boxes(boxes: list[Box], max_crops: int) -> list[Box]:
    n = len(boxes)
    if n == 0 or max_crops <= 0:
        return []
    if n <= max_crops:
        return list(boxes)
    if max_crops == 1:
        return [boxes[n // 2]]
    indices = [int(round(i * (n - 1) / (max_crops - 1))) for i in range(max_crops)]
    seen: set[int] = set()
    sampled: list[Box] = []
    for idx in indices:
        if idx not in seen:
            seen.add(idx)
            sampled.append(boxes[idx])
    return sampled


def _select_tracks(tracks: list[FishTrack], max_tracks: int) -> list[FishTrack]:
    non_empty = [tr for tr in tracks if tr.boxes]
    if len(non_empty) <= max_tracks:
        return non_empty
    ranked = sorted(non_empty, key=lambda tr: (-len(tr.boxes), tr.track_id))
    return ranked[:max_tracks]


class DiseaseClassifier(I.DiseaseClassifier):
    """P4 visual disease stage: Clip + TrackSet -> list[Finding] (kind="visual")."""

    def __init__(self) -> None:
        self._baseline: BaselineClassifier | None = None
        self._model_backend: Any = None
        self._model_checked: bool = False

    def _get_baseline(self) -> BaselineClassifier:
        if self._baseline is None:
            self._baseline = BaselineClassifier()
        return self._baseline

    def _get_backend(self, clip: Clip) -> tuple[Any | None, str]:
        # Synthetic seed clips ("synth:*") are crude 2D OpenCV cartoons intended for
        # plumbing and the classical baseline only (core/synth.py, p4/TODO.md).
        is_synth = isinstance(clip.source, str) and clip.source.startswith("synth:")
        if is_synth:
            return self._get_baseline(), "baseline"

        if not self._model_checked:
            self._model_checked = True
            try:
                from p4.model import ModelClassifier

                model = ModelClassifier()
                if hasattr(model, "ensure_loaded"):
                    model.ensure_loaded()
                self._model_backend = model
            except (ImportError, FileNotFoundError):
                self._model_backend = None
            except Exception:
                self._model_backend = None

        if self._model_backend is not None:
            return self._model_backend, "model"
        if C.ALLOW_BASELINE_ON_REAL_VIDEO:
            return self._get_baseline(), "baseline"
        return None, "none"

    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]:
        try:
            return self._run_impl(clip, tracks)
        except Exception:
            return []

    def _run_impl(self, clip: Clip, tracks: TrackSet) -> list[Finding]:
        if clip is None or tracks is None or not tracks.tracks:
            return []

        is_synth = isinstance(clip.source, str) and clip.source.startswith("synth:")
        backend, backend_name = self._get_backend(clip)
        if backend is None:
            return []

        selected = _select_tracks(tracks.tracks, C.MAX_TRACKS_PER_CLIP)
        if not selected:
            return []

        needed: dict[int, list[tuple[int, Box]]] = {}
        for tr in selected:
            for box in _sample_boxes(tr.boxes, C.MAX_CROPS_PER_TRACK):
                needed.setdefault(int(box.frame_idx), []).append((int(tr.track_id), box))

        if not needed:
            return []

        max_frame_idx = max(needed.keys())
        nonzero_frames = [f for f in needed.keys() if f > 0]
        stride = math.gcd(*nonzero_frames) if nonzero_frames else 1
        stride = max(stride, 1)

        min_crop_px = C.MIN_CROP_PX if is_synth else C.REAL_MIN_CROP_PX
        min_valid_crops = 1 if is_synth else C.REAL_MIN_VALID_CROPS
        min_frac_pos = C.MIN_FRAC_POSITIVE if is_synth else C.REAL_MIN_FRAC_POSITIVE
        min_conf = C.FINDING_MIN_CONF if is_synth else C.REAL_FINDING_MIN_CONF

        is_top_down = (clip.meta or {}).get("view") == "top_down"
        active_labels = tuple(
            lbl
            for lbl in L.VISUAL_LABELS
            if not (C.SKIP_FIN_DAMAGE_TOP_DOWN and is_top_down and lbl == "fin_damage")
        )
        if not active_labels:
            return []

        # Stats keyed by (track_id, label)
        stats: dict[tuple[int, str], _LabelStats] = {}

        for frame_idx, t_sec, frame in clip.iter_frames(stride=stride):
            if frame_idx > max_frame_idx:
                break
            targets = needed.get(frame_idx)
            if not targets or frame is None:
                continue

            safe_t = max(float(t_sec), 0.0)
            if clip.n_frames > 0 and clip.duration > 0:
                safe_t = min(safe_t, clip.duration)

            for track_id, box in targets:
                crop = video.crop_box(frame, box, pad=C.CROP_PAD)
                if crop is None or crop.ndim < 2:
                    continue
                if crop.shape[0] < min_crop_px or crop.shape[1] < min_crop_px:
                    continue

                probs = backend.predict(crop)
                if not isinstance(probs, dict):
                    continue

                for label in active_labels:
                    raw = probs.get(label, 0.0)
                    if not isinstance(raw, (int, float)) or not math.isfinite(raw):
                        prob = 0.0
                    else:
                        prob = min(max(float(raw), 0.0), 1.0)
                    key = (track_id, label)
                    st = stats.get(key)
                    if st is None:
                        st = _LabelStats()
                        stats[key] = st
                    st.update(prob, safe_t, crop)

        findings: list[Finding] = []
        for (track_id, label) in sorted(stats.keys()):
            st = stats[(track_id, label)]
            if st.n_crops < min_valid_crops or st.n_pos == 0:
                continue
            frac_pos = st.n_pos / float(st.n_crops)
            mean_prob = st.sum_pos_prob / float(st.n_pos)
            if frac_pos < min_frac_pos or mean_prob < min_conf:
                continue

            t_start = 0.0 if st.t_start is None else float(st.t_start)
            t_end = t_start if st.t_end is None else max(float(st.t_end), t_start)

            snap_path = f"{C.SNAPSHOT_DIR}/{clip.clip_id}_t{track_id}_{label}.jpg"
            saved_path: str | None = None
            if st.best_crop is not None:
                try:
                    saved_path = video.save_image(st.best_crop, snap_path)
                except Exception:
                    saved_path = None

            findings.append(
                Finding(
                    kind="visual",
                    label=label,
                    confidence=min(max(float(mean_prob), 0.0), 1.0),
                    t_start=t_start,
                    t_end=t_end,
                    track_id=track_id,
                    evidence={
                        "n_crops": st.n_crops,
                        "frac_positive": round(frac_pos, 4),
                        "mean_prob": round(mean_prob, 4),
                        "backend": backend_name,
                    },
                    snapshot_path=saved_path,
                    source="p4.disease",
                )
            )

        return findings

