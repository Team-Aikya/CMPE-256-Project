"""Annotated video renderer (owner: P1, task P1-04).

render_annotated(clip, tracks, report, out_path) -> out_path, or "" when the clip has no frames.
Boxes are coloured by the worst alert covering that track at that time (green normal, orange warning, red
critical), a banner lists the active alerts, and a timeline strip at the bottom shows every alert over time.
"""
from __future__ import annotations

import bisect
import os
import shutil
import subprocess
from typing import Optional

import cv2

from core.labels import SEVERITY_RANK
from core.schemas import Alert, Clip, Report, TrackSet

GREEN, ORANGE, RED, BLUE = (60, 200, 60), (0, 140, 255), (40, 40, 230), (200, 160, 60)
SEVERITY_COLOR = {"info": BLUE, "warning": ORANGE, "critical": RED}
STRIP_H = 16
MAX_GAP_S = 1.5  # keep drawing a track's last box this long after its last detection


def _active(alerts: list[Alert], t: float) -> list[Alert]:
    return [a for a in alerts if a.t_start <= t <= a.t_end]


def track_color(track_id: int, t: float, alerts: list[Alert]) -> tuple:
    """Green unless an active alert names this track; then the colour of the worst such alert."""
    worst: Optional[str] = None
    for a in _active(alerts, t):
        if track_id in a.track_ids and (worst is None or SEVERITY_RANK.get(a.severity, 0) > SEVERITY_RANK.get(worst, 0)):
            worst = a.severity
    if worst is None:
        return GREEN
    return RED if worst == "critical" else ORANGE


class _TrackIndex:
    """Fast 'box of track X at time t' lookup."""

    def __init__(self, tracks: TrackSet):
        self.items = []
        for tr in tracks.tracks:
            boxes = sorted(tr.boxes, key=lambda b: b.t)
            if boxes:
                self.items.append((tr.track_id, [b.t for b in boxes], boxes))

    def at(self, t: float):
        for tid, ts, boxes in self.items:
            i = bisect.bisect_right(ts, t + 1e-6) - 1
            if i >= 0 and t - ts[i] <= MAX_GAP_S:
                yield tid, boxes[i]


def _text(img, s: str, org, scale: float, color=(255, 255, 255), thick: int = 1):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick + 2, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


def draw_frame(frame, t: float, index: _TrackIndex, alerts: list[Alert], duration: float):
    """Return a copy of `frame` (BGR) with boxes, banner and timeline drawn for time `t`."""
    img = frame.copy()
    h, w = img.shape[:2]
    scale = max(0.4, min(w, 1280) / 1000)
    for tid, b in index.at(t):
        color = track_color(tid, t, alerts)
        p1 = (int(b.x1 * w), int(b.y1 * h))
        p2 = (int(b.x2 * w), int(b.y2 * h))
        cv2.rectangle(img, p1, p2, color, 2)
        _text(img, str(tid), (p1[0] + 2, max(p1[1] - 4, 12)), scale * 0.6, color)
    active = sorted(_active(alerts, t), key=lambda a: -SEVERITY_RANK.get(a.severity, 0))[:3]
    if active:
        line_h = int(26 * scale)
        overlay = img.copy()
        cv2.rectangle(overlay, (0, 0), (w, line_h * len(active) + 6), (20, 20, 20), -1)
        img = cv2.addWeighted(overlay, 0.6, img, 0.4, 0)
        max_chars = max(10, int(w / (13 * scale)))
        for i, a in enumerate(active):
            fish = f" (fish {', '.join(map(str, a.track_ids[:3]))})" if a.track_ids else ""
            msg = f"{a.label.replace('_', ' ').capitalize()}{fish}"
            y = line_h * (i + 1) - 4
            cv2.rectangle(img, (4, y - line_h + 8), (10, y + 2), SEVERITY_COLOR.get(a.severity, BLUE), -1)
            cv2.putText(img, msg[:max_chars], (16, y), cv2.FONT_HERSHEY_SIMPLEX, scale * 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    # timeline strip
    y0 = h - STRIP_H
    cv2.rectangle(img, (0, y0), (w, h), (30, 30, 30), -1)
    if duration > 0:
        for a in alerts:
            x1 = int(w * max(0.0, a.t_start) / duration)
            x2 = max(x1 + 2, int(w * min(duration, a.t_end) / duration))
            cv2.rectangle(img, (x1, y0 + 2), (x2, h - 2), SEVERITY_COLOR.get(a.severity, BLUE), -1)
        x = int(w * min(1.0, t / duration))
        cv2.line(img, (x, y0), (x, h), (255, 255, 255), 2)
    return img


def _open_writer(path: str, fps: float, size: tuple):
    for fourcc in ("avc1", "mp4v"):  # avc1 plays in browsers; mp4v is the fallback
        w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*fourcc), fps, size)
        if w.isOpened():
            return w
        w.release()
    return None


def _to_h264(path: str) -> None:
    """Re-encode to H.264 so browsers can play it. Linux OpenCV wheels have no avc1 encoder and fall back to mp4v.
    Best effort: needs ffmpeg on PATH; on any failure the original file is kept."""
    ff = shutil.which("ffmpeg")
    if not ff:
        return
    tmp = path + ".h264.mp4"
    try:
        r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", path, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-preset", "veryfast", "-movflags", "+faststart", "-an", tmp],
                           capture_output=True, timeout=180)
        if r.returncode == 0 and os.path.getsize(tmp) > 0:
            os.replace(tmp, path)
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def render_annotated(clip: Clip, tracks: TrackSet, report: Report, out_path: str) -> str:
    """Write the annotated mp4 and return its path; return "" if the clip has no readable frames."""
    index = _TrackIndex(tracks)
    writer = None
    n = 0
    duration = clip.duration
    for _, t, frame in clip.iter_frames():
        if writer is None:
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            h, w = frame.shape[:2]
            writer = _open_writer(out_path, clip.fps if clip.fps > 0 else 5.0, (w, h))
            if writer is None:
                return ""
        writer.write(draw_frame(frame, t, index, report.alerts, duration))
        n += 1
    if writer is not None:
        writer.release()
    if n:
        _to_h264(out_path)
    return out_path if n else ""
