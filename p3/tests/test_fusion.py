from core.schemas import Clip, Finding, FishTrack, TrackSet
from p3.fusion import AlertFusion


CLIP = Clip(clip_id="fusion", source="empty:", n_frames=100, fps=10.0)
TRACKS = TrackSet(clip_id=CLIP.clip_id, tracks=[FishTrack(track_id=7)])


def _finding(kind: str, label: str, confidence: float, start: float, end: float, source: str, track_id: int | None = 7) -> Finding:
    return Finding(kind=kind, label=label, confidence=confidence, t_start=start, t_end=end, track_id=track_id, evidence={"source_test": True}, source=source)


def test_fusion_merges_findings_and_keeps_sources() -> None:
    findings = [_finding("behavior", "lethargy", 0.6, 1.0, 3.0, "p3.behavior"), _finding("behavior", "lethargy", 0.8, 2.5, 5.0, "p3.behavior")]

    alert = AlertFusion().run(CLIP, TRACKS, findings).alerts[0]

    assert (alert.t_start, alert.t_end) == (1.0, 5.0)
    assert alert.confidence == 0.8
    assert alert.track_ids == [7]
    assert alert.evidence == {"n_findings": 2, "sources": ["p3.behavior"]}


def test_fusion_escalates_overlapping_behavior_and_visual_alerts() -> None:
    findings = [_finding("behavior", "lethargy", 0.8, 1.0, 5.0, "p3.behavior"), _finding("visual", "white_spots", 0.9, 3.0, 7.0, "p4.disease")]

    report = AlertFusion().run(CLIP, TRACKS, findings)

    assert {alert.label for alert in report.alerts} == {"lethargy", "white_spots"}
    assert all(alert.severity == "critical" for alert in report.alerts)
    assert all("behavior and visual" in alert.message for alert in report.alerts)
    assert all(alert.meta["disclaimer"] for alert in report.alerts)


def test_fusion_drops_low_confidence_alerts_but_preserves_findings() -> None:
    findings = [_finding("behavior", "lethargy", 0.1, 0.0, 1.0, "p3.behavior")]

    report = AlertFusion().run(CLIP, TRACKS, findings)

    assert report.alerts == []
    assert report.findings == findings
    assert report.findings is not findings


def test_fusion_ranks_severity_then_confidence_then_label() -> None:
    findings = [
        _finding("visual", "fin_damage", 0.9, 0.0, 1.0, "p4.disease", track_id=None),
        _finding("behavior", "isolation", 1.0, 0.0, 1.0, "p3.behavior"),
        _finding("behavior", "surface_gasping", 0.5, 0.0, 1.0, "p3.behavior"),
        _finding("behavior", "bottom_sitting", 0.9, 0.0, 1.0, "p3.behavior"),
    ]

    report = AlertFusion().run(CLIP, TRACKS, findings)

    assert [alert.label for alert in report.alerts] == ["surface_gasping", "bottom_sitting", "fin_damage", "isolation"]


def test_fusion_keeps_unknown_track_ids_and_handles_empty_input() -> None:
    unknown = _finding("behavior", "isolation", 0.8, 0.0, 1.0, "p3.behavior", track_id=999)

    report = AlertFusion().run(CLIP, TRACKS, [unknown])
    empty = AlertFusion().run(CLIP, TRACKS, [])

    assert report.alerts[0].track_ids == [999]
    assert empty.alerts == []
    assert empty.findings == []
