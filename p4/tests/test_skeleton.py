"""P4-01 skeleton and contract smoke tests."""
from core import fixtures
from core import interfaces as I
from core.schemas import TrackSet, validate_findings
from p4 import config
from p4.disease import DiseaseClassifier


def test_config_required_constants():
    assert config.MAX_CROPS_PER_TRACK == 10
    assert 0.0 < config.MIN_FRAC_POSITIVE <= 1.0
    assert config.MIN_CROP_PX >= 1
    assert 0.0 <= config.FINDING_MIN_CONF <= 1.0


def test_disease_classifier_subclass_and_no_arg_init():
    clf = DiseaseClassifier()
    assert isinstance(clf, I.DiseaseClassifier)


def test_disease_classifier_handles_empty_and_missing():
    clf = DiseaseClassifier()
    for clip in (fixtures.empty_clip(), fixtures.missing_file_clip()):
        tracks = TrackSet(clip_id=clip.clip_id)
        out = clf.run(clip, tracks)
        assert out == []
        assert validate_findings(out, kind="visual", clip=clip, tracks=tracks) == []

