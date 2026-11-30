"""Frame sampling and resizing helpers for P2."""

from __future__ import annotations

import math
from typing import Any


def stride_for(clip: Any, target_fps: float) -> int:
    """Return a safe integer sampling stride for a clip.

    Invalid FPS values deliberately fall back to processing every frame.
    """
    try:
        fps = float(getattr(clip, "fps", 0.0))
        target = float(target_fps)
        if not math.isfinite(fps) or not math.isfinite(target) or fps <= 0 or target <= 0:
            return 1
        return max(1, int(math.ceil(fps / target)))
    except (TypeError, ValueError, OverflowError):
        return 1


def prepare(frame: Any, max_side: int) -> Any:
    """Resize a BGR frame so its longest side is at most ``max_side``."""
    if frame is None:
        return None
    try:
        h, w = frame.shape[:2]
        limit = int(max_side)
        if h <= 0 or w <= 0 or limit <= 0 or max(h, w) <= limit:
            return frame
        scale = limit / float(max(h, w))
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        import cv2
        return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    except Exception:
        return frame

