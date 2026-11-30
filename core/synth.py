"""LOCKED (owner: P1). Deterministic synthetic aquarium clips for the seed benchmark.

A *spec* (JSON-serialisable dict) fully determines both the ground-truth tracks and the rendered frames:
    {"clip_id": str, "seed": int, "fps": 5, "duration_s": 12, "width": 480, "height": 360,
     "fish": [{"id": 1, "move": "normal|surface|bottom|lethargic|erratic|isolated",
               "visual": ["white_spots" | "fin_damage" | "fungus_patch", ...]}]}
These are crude cartoons: they prove plumbing and give a baseline, NOT real-world accuracy.
"""
from __future__ import annotations

import math
from typing import Any, Iterator

import numpy as np

from core.schemas import Box, Clip, FishTrack, TrackSet

FISH_W, FISH_H = 0.09, 0.05

MOVE_LABEL = {
    "surface": "surface_gasping",
    "bottom": "bottom_sitting",
    "lethargic": "lethargy",
    "erratic": "erratic_swimming",
    "isolated": "isolation",
}

# speed in normalized units / second, region = (x0, x1, y0, y1) of the fish CENTRE, turn = heading noise
PROFILES = {
    "normal": dict(speed=0.08, region=(0.30, 0.85, 0.20, 0.80), turn=0.35),
    "surface": dict(speed=0.015, region=(0.30, 0.85, 0.035, 0.09), turn=0.5),
    "bottom": dict(speed=0.003, region=(0.30, 0.85, 0.90, 0.94), turn=1.0),
    "lethargic": dict(speed=0.006, region=(0.30, 0.85, 0.30, 0.70), turn=0.3),
    "erratic": dict(speed=0.40, region=(0.30, 0.85, 0.20, 0.80), turn=None),
    "isolated": dict(speed=0.03, region=(0.07, 0.14, 0.30, 0.70), turn=0.3),
}


def _simulate(spec: dict, fish: dict) -> list[tuple[float, float]]:
    fps = float(spec["fps"])
    n = int(round(spec["duration_s"] * fps))
    dt = 1.0 / fps
    prof = PROFILES[fish.get("move", "normal")]
    rng = np.random.RandomState(int(spec["seed"]) * 1000 + int(fish["id"]))
    x0, x1, y0, y1 = prof["region"]
    x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
    th = rng.uniform(0, 2 * math.pi)
    pts = []
    for _ in range(n):
        pts.append((x, y))
        th = rng.uniform(0, 2 * math.pi) if prof["turn"] is None else th + rng.normal(0, prof["turn"])
        v = prof["speed"] * (1 + rng.normal(0, 0.1))
        x += v * dt * math.cos(th)
        y += v * dt * math.sin(th)
        if x < x0 or x > x1:
            x = min(max(x, x0), x1)
            th = math.pi - th
        if y < y0 or y > y1:
            y = min(max(y, y0), y1)
            th = -th
    return pts


def n_frames(spec: dict) -> int:
    return int(round(spec["duration_s"] * spec["fps"]))


def make_tracks(spec: dict) -> TrackSet:
    """Ground-truth tracks (track_id == fish id)."""
    fps = float(spec["fps"])
    tracks = []
    for fish in spec["fish"]:
        boxes = []
        for i, (cx, cy) in enumerate(_simulate(spec, fish)):
            boxes.append(Box(
                frame_idx=i, t=i / fps,
                x1=max(cx - FISH_W / 2, 0.0), y1=max(cy - FISH_H / 2, 0.0),
                x2=min(cx + FISH_W / 2, 1.0), y2=min(cy + FISH_H / 2, 1.0), conf=1.0))
        tracks.append(FishTrack(track_id=int(fish["id"]), boxes=boxes, meta={"gt": True}))
    return TrackSet(clip_id=spec["clip_id"], tracks=tracks, meta={"source": "synth-ground-truth"})


def expected_from_spec(spec: dict) -> dict:
    findings = []
    for fish in spec["fish"]:
        mv = fish.get("move", "normal")
        if mv in MOVE_LABEL:
            findings.append({"kind": "behavior", "label": MOVE_LABEL[mv], "track_id": int(fish["id"])})
        for v in fish.get("visual", []):
            findings.append({"kind": "visual", "label": v, "track_id": int(fish["id"])})
    return {
        "findings": findings,
        "alert_labels": sorted({f["label"] for f in findings}),
        "normal": len(findings) == 0,
    }


def clip_from_spec(spec: dict, expected: dict | None = None) -> Clip:
    return Clip(
        clip_id=spec["clip_id"], source=f"synth:{spec['clip_id']}",
        fps=float(spec["fps"]), width=int(spec.get("width", 480)), height=int(spec.get("height", 360)),
        n_frames=n_frames(spec),
        meta={"spec": spec, "expected": expected if expected is not None else expected_from_spec(spec)},
    )


# ----------------------------------------------------------------------------- rendering (needs OpenCV)
def _background(w: int, h: int) -> np.ndarray:
    top, bot = np.array([200, 150, 60], float), np.array([90, 50, 10], float)
    ramp = np.linspace(0, 1, h)[:, None] * (bot - top) + top
    return np.repeat(ramp[:, None, :], w, axis=1).astype(np.uint8)


def _draw_fish(cv2, frame, b: Box, fish: dict, w: int, h: int) -> None:
    cx, cy = int(b.cx * w), int(b.cy * h)
    ax, ay = max(int(FISH_W * w * 0.4), 2), max(int(FISH_H * h * 0.45), 2)
    visual = fish.get("visual", [])
    cv2.ellipse(frame, (cx, cy), (ax, ay), 0, 0, 360, (0, 140, 255), -1)
    if "fin_damage" in visual:  # torn tail: only a stub
        cv2.line(frame, (cx - ax, cy), (cx - ax - 2, cy), (0, 110, 200), 1)
    else:
        tail = np.array([[cx - ax + 2, cy], [cx - ax - ax // 2 - 3, cy - ay], [cx - ax - ax // 2 - 3, cy + ay]])
        cv2.fillPoly(frame, [tail], (0, 120, 230))
    cv2.circle(frame, (cx + ax // 2, cy - ay // 3), max(ax // 8, 1), (0, 0, 0), -1)
    rng = np.random.RandomState(1234 + int(fish["id"]))
    if "white_spots" in visual:
        for _ in range(14):
            a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(0, 1)) * 0.85
            cv2.circle(frame, (int(cx + r * ax * math.cos(a)), int(cy + r * ay * math.sin(a))), 1, (255, 255, 255), -1)
    if "fungus_patch" in visual:
        cv2.ellipse(frame, (cx - ax // 4, cy + ay // 5), (max(ax // 3, 2), max(ay // 2, 2)), 0, 0, 360, (225, 225, 225), -1)


def render_frames(spec: dict, stride: int = 1) -> Iterator[tuple[int, float, Any]]:
    import cv2
    w, h = int(spec.get("width", 480)), int(spec.get("height", 360))
    fps = float(spec["fps"])
    ts = make_tracks(spec)
    fish_by_id = {int(f["id"]): f for f in spec["fish"]}
    bg = _background(w, h)
    for i in range(0, n_frames(spec), max(int(stride), 1)):
        frame = bg.copy()
        for tr in ts.tracks:
            _draw_fish(cv2, frame, tr.boxes[i], fish_by_id[tr.track_id], w, h)
        yield i, i / fps, frame
