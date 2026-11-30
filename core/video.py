"""LOCKED (owner: P1). Shared video plumbing: read frames, build a Clip, crop a box, save an image.

Nobody else writes their own video reader; use these helpers so every stage sees identical frames.
"""
from __future__ import annotations

import os
from typing import Any, Iterator, Optional

from core.schemas import Clip


def clip_from_video(path: str, clip_id: Optional[str] = None) -> Clip:
    """Build a Clip from a video file. A missing/unreadable file gives a Clip with n_frames=0 (never raises)."""
    cid = clip_id or os.path.splitext(os.path.basename(path))[0]
    try:
        import cv2
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return Clip(clip_id=cid, source=path)
        fps = float(cap.get(cv2.CAP_PROP_FPS)) or 25.0
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if n <= 0 or n > 50_000_000:  # container lies (raw streams report garbage): count by decoding
            n = 0
            while cap.grab():
                n += 1
        cap.release()
        return Clip(clip_id=cid, source=path, fps=fps, width=w, height=h, n_frames=n)
    except Exception:
        return Clip(clip_id=cid, source=path)


def iter_frames(clip: Clip, stride: int = 1) -> Iterator[tuple[int, float, Any]]:
    """Yield (frame_idx, t_seconds, BGR frame). Yields nothing for missing/unreadable sources."""
    stride = max(int(stride), 1)
    if clip.source.startswith("synth:"):
        spec = clip.meta.get("spec")
        if spec:
            from core import synth
            yield from synth.render_frames(spec, stride=stride)
        return
    if not os.path.isfile(clip.source):
        return
    try:
        import cv2
    except Exception:
        return
    cap = cv2.VideoCapture(clip.source)
    if not cap.isOpened():
        return
    fps = clip.fps if clip.fps > 0 else 25.0
    idx = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % stride == 0:
                yield idx, idx / fps, frame
            idx += 1
    finally:
        cap.release()


def crop_box(frame: Any, box: Any, pad: float = 0.1) -> Any:
    """Crop a normalized box (anything with x1,y1,x2,y2) from a frame, with `pad` fraction of padding.
    Always returns an array with >=1 pixel in each dimension (or None if frame is None)."""
    if frame is None:
        return None
    h, w = frame.shape[:2]
    bw, bh = box.x2 - box.x1, box.y2 - box.y1
    x1 = int(max(0.0, (box.x1 - pad * bw)) * w)
    x2 = int(min(1.0, (box.x2 + pad * bw)) * w + 0.999)
    y1 = int(max(0.0, (box.y1 - pad * bh)) * h)
    y2 = int(min(1.0, (box.y2 + pad * bh)) * h + 0.999)
    x1, y1 = min(x1, w - 1), min(y1, h - 1)
    x2, y2 = max(x2, x1 + 1), max(y2, y1 + 1)
    return frame[y1:y2, x1:x2]


def save_image(img: Any, path: str) -> str:
    """Write an image (creating parent dirs). Returns the path. Snapshots go under data/snapshots/."""
    import cv2
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    cv2.imwrite(path, img)
    return path
