"""LOCKED (owner: P1). Seed benchmark loader. The data lives in tests/fixtures/seed_clips.json
(regenerate with `make fixtures`; never hand-edit)."""
from __future__ import annotations

import json
import os

from core import synth
from core.schemas import Clip

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED_PATH = os.path.join(ROOT, "tests", "fixtures", "seed_clips.json")


def load_seed() -> list[dict]:
    """[{"spec": {...}, "expected": {...}, "description": str}, ...]"""
    with open(SEED_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["clips"]


def seed_clips() -> list[Clip]:
    return [synth.clip_from_spec(c["spec"], c["expected"]) for c in load_seed()]


REAL_PATH = os.path.join(ROOT, "resources", "benchmark", "real_clips.json")


def real_clips(labeled_only: bool = False) -> list[Clip]:
    """Real video clips listed in resources/benchmark/real_clips.json whose files exist locally (others are
    skipped silently, videos are not in git). `clip.meta` gets "labeled", "description" and "expected"
    (None while unlabeled; otherwise {"alert_labels": [...], "normal": bool, "windows": [...]})."""
    if not os.path.isfile(REAL_PATH):
        return []
    from core import video
    out = []
    with open(REAL_PATH, "r", encoding="utf-8") as f:
        entries = json.load(f).get("clips", [])
    for e in entries:
        path = os.path.join(ROOT, e["path"])
        if not os.path.isfile(path) or (labeled_only and not e.get("labeled")):
            continue
        clip = video.clip_from_video(path, e["clip_id"])
        clip.meta = {"expected": e.get("expected"), "labeled": bool(e.get("labeled")), "view": e.get("view", "side"),
                     "description": e.get("description", "")}
        out.append(clip)
    return out


def empty_clip() -> Clip:
    """Zero frames. Every stage must return an empty-but-valid result."""
    return Clip(clip_id="empty", source="empty:", fps=5.0, width=320, height=240, n_frames=0)


def missing_file_clip() -> Clip:
    """Claims 50 frames but the file does not exist. Every stage must not raise."""
    return Clip(clip_id="missing", source="/nonexistent/does_not_exist.mp4", fps=5.0, width=320, height=240, n_frames=50)
