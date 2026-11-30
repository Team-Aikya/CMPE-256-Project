from core import interfaces
from core.schemas import Box, Clip, Finding, FishTrack, TrackSet
from p3.behavior import BehaviorAnalyzer, _merge_findings


CLIP = Clip(clip_id="behavior", source="empty:", fps=1.0)


def _track(track_id: int, centers: list[tuple[float, float]]) -> FishTrack:
    return FishTrack(
        track_id=track_id,
        boxes=[
            Box(
                frame_idx=frame_idx,
                t=float(frame_idx),
                x1=cx - 0.02,
                y1=cy - 0.01,
                x2=cx + 0.02,
                y2=cy + 0.01,
            )
            for frame_idx, (cx, cy) in enumerate(centers)
        ],
    )


def test_behavior_analyzer_emits_scored_surface_finding() -> None:
    tracks = TrackSet(
        clip_id=CLIP.clip_id,
        tracks=[_track(7, [(0.4, 0.1)] * 10)],
    )

    findings = BehaviorAnalyzer().run(CLIP, tracks)

    surface = [finding for finding in findings if finding.label == "surface_gasping"]
    assert surface
    assert all(isinstance(finding, Finding) for finding in findings)
    assert all(finding.kind == "behavior" for finding in findings)
    assert all(finding.track_id == 7 for finding in findings)
    assert all(finding.source == "p3.behavior" for finding in findings)
    assert all(0.0 <= finding.confidence <= 1.0 for finding in findings)
    assert surface[0].t_start == 0.0
    assert surface[0].t_end == 9.0
    assert "frac_top" in surface[0].evidence


def test_behavior_analyzer_skips_empty_and_short_tracks() -> None:
    tracks = TrackSet(
        clip_id=CLIP.clip_id,
        tracks=[FishTrack(track_id=1), _track(2, [(0.4, 0.1)])],
    )

    analyzer = BehaviorAnalyzer()

    assert analyzer.run(CLIP, TrackSet(clip_id=CLIP.clip_id)) == []
    assert analyzer.run(CLIP, tracks) == []
    assert analyzer.run(None, tracks) == []


def test_behavior_analyzer_merges_overlapping_same_label_windows() -> None:
    first = Finding(
        kind="behavior", label="lethargy", confidence=0.4,
        t_start=1.0, t_end=3.0, track_id=2, evidence={"first": True},
        source="p3.behavior",
    )
    second = Finding(
        kind="behavior", label="lethargy", confidence=0.8,
        t_start=2.5, t_end=5.0, track_id=2, evidence={"second": True},
        source="p3.behavior",
    )

    merged = _merge_findings([first, second])

    assert len(merged) == 1
    assert merged[0].confidence == 0.8
    assert (merged[0].t_start, merged[0].t_end) == (1.0, 5.0)
    assert merged[0].evidence["merged_count"] == 2


def test_behavior_analyzer_is_a_real_stage() -> None:
    assert isinstance(BehaviorAnalyzer(), interfaces.BehaviorAnalyzer)
