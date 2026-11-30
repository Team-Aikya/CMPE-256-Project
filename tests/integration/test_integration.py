"""`make test-integration MEMBER=pN`: YOUR real stages + mocks for everyone else, driven by the real
Pipeline over every seed clip. Proves your slice plugs into the others. `MEMBER=all` = everything real."""
import os

import pytest

from core import fixtures
from core.orchestrator import Pipeline
from core.registry import MEMBER_STAGES, STAGES, Registry, RegistryError, RegistryMissing, make, parse_real
from core.schemas import validate_report
from tests.contract_checks import skip_or_fail

MEMBER = os.environ.get("MEMBER", "p1").lower()
REAL = parse_real(MEMBER) if MEMBER != "p1" else set()
CLIPS = fixtures.seed_clips()


@pytest.fixture(scope="module")
def pipeline():
    for stage in sorted(REAL):
        try:
            make(stage, real=True)
        except RegistryMissing as e:
            skip_or_fail(f"{MEMBER}: real {stage} not written yet ({e})")
        except RegistryError as e:
            pytest.fail(f"{MEMBER}: real {stage} is broken: {e}")
    return Pipeline(Registry(real=REAL))


@pytest.mark.parametrize("clip", CLIPS, ids=[c.clip_id for c in CLIPS])
def test_pipeline_on_seed_clip(pipeline, clip):
    report = pipeline.analyze(clip)
    assert report.errors == [], f"stage errors: {report.errors}"
    assert not validate_report(report, clip)
    for stage in STAGES:
        assert report.meta["modes"][stage] == ("real" if stage in REAL else "mock")


def test_pipeline_survives_degenerate_clips(pipeline):
    for clip in (fixtures.empty_clip(), fixtures.missing_file_clip()):
        report = pipeline.analyze(clip)
        assert report.errors == [], f"{clip.clip_id}: {report.errors}"
        assert not validate_report(report, clip)
