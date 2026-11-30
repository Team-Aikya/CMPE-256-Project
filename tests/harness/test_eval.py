"""Scorecard logic (owner: P1)."""
import importlib.util
import os

from core import fixtures
from core.orchestrator import Pipeline
from core.registry import Registry
from core.schemas import Alert

spec = importlib.util.spec_from_file_location("eval_script", os.path.join(fixtures.ROOT, "scripts", "eval.py"))
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def A(label, t0, t1):
    return Alert(label=label, severity="warning", confidence=0.9, t_start=t0, t_end=t1)


def test_mocks_score_perfect_on_seed():
    res = ev.build_scorecard(Pipeline(Registry(real=set())), fixtures.seed_clips(), [])
    assert res["micro_precision_recall_f1"][2] == 1.0 and res["mode"] == "all mocks" and res["stage_errors"] == 0


def test_wrong_report_lowers_precision_and_recall():
    exp = {"alert_labels": ["lethargy"], "normal": False,
           "windows": [{"label": "lethargy", "t_start": 5, "t_end": 10}]}
    assert ev.score_real_clip([A("lethargy", 6, 8)], exp) == (1, 0, 0)
    assert ev.score_real_clip([A("lethargy", 20, 25)], exp) == (0, 1, 1)         # right label, wrong time
    assert ev.score_real_clip([A("lethargy", 6, 8), A("isolation", 0, 30)], exp) == (1, 1, 0)
    assert ev.prf(1, 1, 0)[0] == 0.5


def test_label_level_fallback_and_healthy_clip():
    assert ev.score_real_clip([A("lethargy", 0, 1)], {"alert_labels": [], "normal": True, "windows": []}) == (0, 1, 0)
    assert ev.score_real_clip([], {"alert_labels": ["lethargy"], "normal": False}) == (0, 0, 1)


def test_helpers():
    assert ev.false_alarms_per_minute(3, 60) == 3.0 and ev.false_alarms_per_minute(3, 0) == 0.0
    assert ev.stage_speed(20, {"perception": 2.0, "x": 0}) == {"perception": 10.0}
    assert ev.mode_key({"perception": "real", "behavior": "mock", "disease": "mock", "fusion": "mock"}) == "REAL=perception"
