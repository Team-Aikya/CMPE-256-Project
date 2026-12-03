"""Lightweight IoU/centroid fish tracker."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from core.schemas import Box, FishTrack
from p2 import config
from p2.detector import Detection


def _iou(a: Detection, b: Detection) -> float:
    ix1, iy1 = max(a.x1, b.x1), max(a.y1, b.y1)
    ix2, iy2 = min(a.x2, b.x2), min(a.y2, b.y2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    aa = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    ab = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    union = aa + ab - inter
    return inter / union if union > 0 else 0.0


def _center(d: Detection) -> tuple[float, float]:
    return ((d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2)


@dataclass
class _State:
    track_id: int
    boxes: list[Box] = field(default_factory=list)
    last: Detection | None = None
    last_frame: int = -1
    last_t: float = 0.0
    velocity: tuple[float, float] = (0.0, 0.0)
    missed: int = 0
    closed: bool = False


class FishTracker:
    def __init__(self, max_gap: int = config.MAX_GAP, min_track_len: int = config.MIN_TRACK_LEN,
                 strong_short_conf: float | None = None,
                 strong_short_area: float = 0.0,
                 max_interpolation_jump: float | None = None,
                 strong_ambiguous_conf: float | None = None,
                 strong_ambiguous_area: float = 0.0) -> None:
        self.max_gap = max(0, int(max_gap))
        self.min_track_len = max(1, int(min_track_len))
        self.strong_short_conf = strong_short_conf
        self.strong_short_area = strong_short_area
        self.max_interpolation_jump = max_interpolation_jump
        self.strong_ambiguous_conf = strong_ambiguous_conf
        self.strong_ambiguous_area = strong_ambiguous_area
        self._states: list[_State] = []
        self._next_id = 1
        self._frames: list[tuple[int, float]] = []

    @staticmethod
    def _ambiguous_merged_box(det: Detection, active: list[_State], frame_idx: int) -> bool:
        """Do not give one crowded detection to either of two predicted fish."""
        if len(active) < 2:
            return False
        areas = [(s.last.x2 - s.last.x1) * (s.last.y2 - s.last.y1)
                 for s in active if s.last is not None and s.missed <= 1]
        area_ratio = (config.AMBIGUOUS_AREA_RATIO if det.conf > config.AMBIGUOUS_LOW_CONF_MAX
                      else config.AMBIGUOUS_LOW_CONF_AREA_RATIO)
        if not areas or (det.x2 - det.x1) * (det.y2 - det.y1) < \
                area_ratio * sorted(areas)[len(areas) // 2]:
            return False
        inside = 0
        margin = config.AMBIGUOUS_MARGIN
        for state in active:
            if state.last is None:
                continue
            gap = max(1, frame_idx - state.last_frame)
            cx, cy = _center(state.last)
            px = cx + state.velocity[0] * gap
            py = cy + state.velocity[1] * gap
            if det.x1 - margin <= px <= det.x2 + margin and \
                    det.y1 - margin <= py <= det.y2 + margin:
                inside += 1
                if inside >= 2:
                    return True
        return False

    def update(self, detections: list[Detection], frame_idx: int, t: float) -> None:
        try:
            dets = list(detections or [])
            frame_idx = int(frame_idx)
            t = float(t)
            if self._frames and frame_idx <= self._frames[-1][0]:
                return
            self._frames.append((frame_idx, t))
            active = [s for s in self._states if not s.closed]
            # A strong, large model box may be one foreground fish crossing
            # two tracks. Preserve that observation; discard weak merges.
            dets = [det for det in dets if (
                self.strong_ambiguous_conf is not None and
                det.conf >= self.strong_ambiguous_conf and
                (det.x2 - det.x1) * (det.y2 - det.y1) >= self.strong_ambiguous_area
            ) or not self._ambiguous_merged_box(det, active, frame_idx)]
            costs: list[list[float]] = []
            for si, state in enumerate(active):
                if state.last is None:
                    costs.append([1e6] * len(dets))
                    continue
                gap = max(1, frame_idx - state.last_frame)
                px, py = _center(state.last)
                pred = Detection(state.last.x1 + state.velocity[0] * gap,
                                 state.last.y1 + state.velocity[1] * gap,
                                 state.last.x2 + state.velocity[0] * gap,
                                 state.last.y2 + state.velocity[1] * gap,
                                 state.last.conf)
                row: list[float] = []
                for det in dets:
                    dx, dy = _center(det)
                    dc = math.hypot(dx - (px + state.velocity[0] * gap), dy - (py + state.velocity[1] * gap))
                    iou = _iou(pred, det)
                    if iou >= config.MIN_ASSOC_IOU or dc <= config.MAX_ASSOC_DISTANCE:
                        row.append(config.ASSOC_IOU_WEIGHT * (1.0 - iou) + dc)
                    else:
                        row.append(1e6)
                costs.append(row)
            used_states: set[int] = set()
            used_dets: set[int] = set()
            assignments: list[tuple[int, int]] = []
            if active and dets:
                try:
                    import numpy as np
                    from scipy.optimize import linear_sum_assignment
                    matrix = np.asarray(costs, dtype=float)
                    state_ids, det_ids = linear_sum_assignment(matrix)
                    assignments = [(int(si), int(di)) for si, di in zip(state_ids, det_ids)
                                   if matrix[si, di] < 1e6]
                except Exception:
                    # Keep P2 usable in minimal installations without SciPy.
                    candidates = sorted((costs[si][di], si, di)
                                        for si in range(len(active)) for di in range(len(dets))
                                        if costs[si][di] < 1e6)
                    for _, si, di in candidates:
                        if si not in used_states and di not in used_dets:
                            assignments.append((si, di))
                            used_states.add(si)
                            used_dets.add(di)
            for si, di in assignments:
                state, det = active[si], dets[di]
                self._append(state, det, frame_idx, t)
                used_states.add(si)
                used_dets.add(di)

            for si, state in enumerate(active):
                if si not in used_states:
                    state.missed += 1
                    if state.missed > self.max_gap:
                        state.closed = True

            for di, det in enumerate(dets):
                if di not in used_dets:
                    state = _State(self._next_id)
                    self._next_id += 1
                    self._states.append(state)
                    self._append(state, det, frame_idx, t)
        except Exception:
            return

    @staticmethod
    def _append(state: _State, det: Detection, frame_idx: int, t: float) -> None:
        if state.last is not None and frame_idx > state.last_frame:
            frame_gap = max(1, frame_idx - state.last_frame)
            old_x, old_y = _center(state.last)
            new_x, new_y = _center(det)
            # Store velocity in normalized units per original video frame;
            # update() multiplies it by a frame gap when predicting.
            state.velocity = ((new_x - old_x) / frame_gap, (new_y - old_y) / frame_gap)
        state.boxes.append(Box(frame_idx, t, det.x1, det.y1, det.x2, det.y2, det.conf))
        state.last, state.last_frame, state.last_t, state.missed = det, frame_idx, t, 0

    def finish(self) -> list[FishTrack]:
        out: list[FishTrack] = []
        for state in self._states:
            if len(state.boxes) < self.min_track_len:
                # Keep a nearly long-enough, clearly large fish when a busy
                # scene briefly occludes it. Short weak clutter stays out.
                if (self.strong_short_conf is None or
                        len(state.boxes) < self.min_track_len - 1 or
                        not any(b.conf >= self.strong_short_conf and
                                b.w * b.h >= self.strong_short_area
                                for b in state.boxes)):
                    continue
            boxes = self._interpolate(state.boxes)
            out.append(FishTrack(state.track_id, boxes, {"detector": "classical"}))
        return out

    def _interpolate(self, boxes: list[Box]) -> list[Box]:
        if len(boxes) < 2:
            return list(boxes)
        result: list[Box] = []
        for a, b in zip(boxes, boxes[1:]):
            result.append(a)
            gap = b.frame_idx - a.frame_idx
            missing = [(idx, timestamp) for idx, timestamp in self._frames
                       if a.frame_idx < idx < b.frame_idx]
            jump = math.hypot(a.cx - b.cx, a.cy - b.cy)
            if (len(missing) <= self.max_gap and
                    (self.max_interpolation_jump is None or
                     jump <= self.max_interpolation_jump)):
                for idx, timestamp in missing:
                    j = idx - a.frame_idx
                    u = j / gap
                    result.append(Box(
                        frame_idx=idx,
                        t=timestamp,
                        x1=a.x1 + u * (b.x1 - a.x1), y1=a.y1 + u * (b.y1 - a.y1),
                        x2=a.x2 + u * (b.x2 - a.x2), y2=a.y2 + u * (b.y2 - a.y2),
                        conf=min(a.conf, b.conf) * config.INTERPOLATED_CONF_SCALE))
        result.append(boxes[-1])
        return result

