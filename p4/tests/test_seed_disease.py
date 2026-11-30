"""P4-05 end-to-end seed clip tests for DiseaseClassifier."""
import os

from core import fixtures
from core.mocks import MockPerception
from core.schemas import Box, FishTrack, TrackSet, validate_findings
from p4.disease import DiseaseClassifier


def test_seed_clips_match_expected_visual_labels():
    clf = DiseaseClassifier()
    perc = MockPerception()

    for clip in fixtures.seed_clips():
        tracks = perc.run(clip)
        findings = clf.run(clip, tracks)
        assert validate_findings(findings, kind="visual", clip=clip, tracks=tracks) == []

        expected_pairs = {
            (f["label"], f["track_id"])
            for f in clip.meta["expected"]["findings"]
            if f["kind"] == "visual"
        }
        got_pairs = {(f.label, f.track_id) for f in findings}
        assert got_pairs == expected_pairs, f"{clip.clip_id}: expected {expected_pairs}, got {got_pairs}"

        for f in findings:
            assert f.source == "p4.disease"
            assert f.evidence["backend"] in ("baseline", "model")
            assert f.evidence["n_crops"] > 0
            assert f.snapshot_path is not None
            assert os.path.isfile(f.snapshot_path)

        if clip.clip_id == "normal_baseline":
            assert findings == []


def test_more_than_20_tracks_capped_and_tiny_crops_skipped():
    clf = DiseaseClassifier()
    clip = fixtures.seed_clips()[0]
    many_tracks = [
        FishTrack(
            track_id=i,
            boxes=[Box(frame_idx=0, t=0.0, x1=0.1, y1=0.1, x2=0.105, y2=0.105)],  # tiny crop (<16 px)
        )
        for i in range(1, 26)
    ]
    ts = TrackSet(clip_id=clip.clip_id, tracks=many_tracks)
    out = clf.run(clip, ts)
    assert out == []


def test_real_clip_without_weights_returns_empty_safely(monkeypatch, tmp_path):
    """Works offline with no weights present: seed clips use baseline; real videos return [] rather than noisy baseline guesses."""
    import p4.model as model_mod
    from core.schemas import Clip

    monkeypatch.setattr(model_mod, "DEFAULT_WEIGHTS_PATH", tmp_path / "missing.joblib")
    clf = DiseaseClassifier()
    # Seed clip still uses baseline fallback
    seed_clip = fixtures.seed_clips()[0]
    seed_backend, seed_name = clf._get_backend(seed_clip)
    assert seed_name == "baseline"
    assert seed_backend is not None

    # Real clip without weights returns empty safely (no baseline false alarms)
    real_clip = Clip(clip_id="fake_real", source=str(tmp_path / "video.mp4"), fps=5.0, n_frames=10)
    ts = TrackSet(
        clip_id="fake_real",
        tracks=[FishTrack(track_id=1, boxes=[Box(frame_idx=0, t=0.0, x1=0.1, y1=0.1, x2=0.5, y2=0.5)])],
    )
    assert clf.run(real_clip, ts) == []


def test_top_down_view_skips_fin_damage():
    """Top-down camera clips cannot resolve fin_damage (fins viewed edge-on)."""
    clf = DiseaseClassifier()
    perc = MockPerception()
    fin_clip = next(c for c in fixtures.seed_clips() if c.clip_id == "fin_damage")
    # Shallow copy with top_down view metadata (do not mutate fixture)
    from core.schemas import Clip

    td_clip = Clip(
        clip_id=fin_clip.clip_id,
        source=fin_clip.source,
        fps=fin_clip.fps,
        width=fin_clip.width,
        height=fin_clip.height,
        n_frames=fin_clip.n_frames,
        meta={**fin_clip.meta, "view": "top_down"},
    )
    findings = clf.run(td_clip, perc.run(td_clip))
    assert all(f.label != "fin_damage" for f in findings)


