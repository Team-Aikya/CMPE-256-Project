"""Video IO and the real-clip loader (owner: P1)."""
import json

import cv2
import numpy as np

from core import fixtures, video
from core.orchestrator import Pipeline
from core.registry import Registry
from core.schemas import validate_report


def _write_mp4(path, n=12, fps=5, size=(64, 48)):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(n):
        w.write(np.full((size[1], size[0], 3), i * 10, np.uint8))
    w.release()


def test_clip_from_video_and_iter_frames(tmp_path):
    p = tmp_path / "t.mp4"
    _write_mp4(p)
    clip = video.clip_from_video(str(p))
    assert (clip.n_frames, clip.width, clip.height) == (12, 64, 48) and abs(clip.fps - 5) < 0.01
    assert len(list(clip.iter_frames())) == 12
    assert len(list(clip.iter_frames(stride=4))) == 3
    idx, t, _ = list(clip.iter_frames(stride=4))[1]
    assert idx == 4 and abs(t - 0.8) < 1e-6


def test_clip_from_missing_video_never_raises(tmp_path):
    clip = video.clip_from_video(str(tmp_path / "nope.mp4"))
    assert clip.n_frames == 0 and list(clip.iter_frames()) == []


def test_crop_box_always_returns_pixels():
    frame = np.zeros((48, 64, 3), np.uint8)

    class B:  # degenerate box
        x1 = x2 = 0.5
        y1 = y2 = 0.5
    assert video.crop_box(frame, B).size > 0


def test_real_clips_loader_skips_missing_and_keeps_labels(tmp_path, monkeypatch):
    p = tmp_path / "real.mp4"
    _write_mp4(p)
    manifest = tmp_path / "real_clips.json"
    entries = [
        {"clip_id": "have", "path": str(p), "labeled": False, "expected": None},
        {"clip_id": "labeled", "path": str(p), "labeled": True,
         "expected": {"alert_labels": ["lethargy"], "normal": False, "windows": []}},
        {"clip_id": "gone", "path": str(tmp_path / "missing.mp4"), "labeled": True, "expected": None},
    ]
    manifest.write_text(json.dumps({"clips": entries}))
    monkeypatch.setattr(fixtures, "REAL_PATH", str(manifest))
    monkeypatch.setattr(fixtures, "ROOT", "/")  # absolute paths in the manifest resolve as-is
    clips = fixtures.real_clips()
    assert [c.clip_id for c in clips] == ["have", "labeled"]
    assert [c.clip_id for c in fixtures.real_clips(labeled_only=True)] == ["labeled"]
    assert clips[0].meta["expected"] is None and clips[1].meta["expected"]["alert_labels"] == ["lethargy"]
    rep = Pipeline(Registry(real=set())).analyze(clips[0])  # mocks must cope with unlabeled real clips
    assert rep.errors == [] and not validate_report(rep, clips[0])
