from core import interfaces
from core.schemas import Clip, Finding, FishTrack, Report, TrackSet
from p3.behavior import BehaviorAnalyzer
from p3.fusion import AlertFusion


def _clip() -> Clip:
    return Clip(clip_id="skeleton", source="empty:", n_frames=0)


def _tracks() -> TrackSet:
    return TrackSet(
        clip_id="skeleton",
        tracks=[FishTrack(track_id=7)],
    )


def test_behavior_skeleton_is_a_real_stage_and_returns_no_findings() -> None:
    analyzer = BehaviorAnalyzer()

    assert isinstance(analyzer, interfaces.BehaviorAnalyzer)
    assert analyzer.run(_clip(), _tracks()) == []


def test_fusion_skeleton_returns_valid_empty_alert_report() -> None:
    fusion = AlertFusion()
    findings = [
        Finding(
            kind="behavior",
            label="lethargy",
            confidence=0.5,
            t_start=0.0,
            t_end=1.0,
            track_id=7,
        )
    ]

    report = fusion.run(_clip(), _tracks(), findings)

    assert isinstance(fusion, interfaces.AlertFusion)
    assert isinstance(report, Report)
    assert report.clip_id == "skeleton"
    assert len(report.alerts) == 1
    assert report.alerts[0].label == "lethargy"
    assert report.findings == findings
    assert report.findings is not findings
    assert report.n_tracks == 1
