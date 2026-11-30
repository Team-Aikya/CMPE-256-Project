"""Shared contract tests against YOUR REAL class. `make test-pN` selects stages via CONTRACT_STAGES.
Skipped until your class exists; `STRICT=1` turns the skip into a failure."""
import os

import pytest

from core.registry import STAGES, RegistryError, RegistryMissing, load_class, REAL_PATHS, make
from tests.contract_checks import check_stage, skip_or_fail

SELECTED = [s for s in os.environ.get("CONTRACT_STAGES", ",".join(STAGES)).split(",") if s]


@pytest.mark.parametrize("stage", SELECTED)
def test_real_class_honours_contract(stage):
    try:
        inst = make(stage, real=True)
    except RegistryMissing as e:
        skip_or_fail(f"{stage}: real class not written yet ({e}); expected {REAL_PATHS[stage]}")
    except RegistryError as e:
        pytest.fail(f"{stage}: real class is broken: {e}")
    check_stage(stage, inst)
