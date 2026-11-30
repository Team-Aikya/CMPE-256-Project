from core import fixtures
from core.mocks import MockDiseaseClassifier, MockPerception
from p3.behavior import BehaviorAnalyzer
from p3.fusion import AlertFusion


def test_seed_fusion_matches_expected_alert_labels() -> None:
    perception = MockPerception()
    disease = MockDiseaseClassifier()
    behavior = BehaviorAnalyzer()
    fusion = AlertFusion()

    for clip in fixtures.seed_clips():
        tracks = perception.run(clip)
        findings = behavior.run(clip, tracks) + disease.run(clip, tracks)
        report = fusion.run(clip, tracks, findings)
        assert sorted({alert.label for alert in report.alerts}) == sorted(clip.meta["expected"]["alert_labels"]), clip.clip_id

        if clip.clip_id == "normal_baseline":
            assert report.alerts == []
        if clip.clip_id == "mixed_sick_fish":
            assert any(alert.severity == "critical" for alert in report.alerts)
