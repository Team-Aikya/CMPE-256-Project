"""Tests for p3.autotune (AutoML / k-fold / importance) and p3.feedback (feedback loop)."""
from __future__ import annotations

import json

from core import fixtures
from core.mocks import MockPerception
from p3 import autotune as A
from p3 import feedback as F
from p3 import thresholds as T
from p3.behavior import BehaviorAnalyzer


def test_fast_predict_matches_behavior_analyzer() -> None:
    for clip in fixtures.seed_clips():
        tracks = MockPerception().run(clip)
        expected = {f.label for f in BehaviorAnalyzer().run(clip, tracks)}
        assert A.predict(A.sample_from(clip, tracks, [], clip.clip_id)) == expected, clip.clip_id


def test_patched_restores_thresholds() -> None:
    before = A.shipped_params()
    with A.patched({"SLOW": 9.9}):
        assert T.SLOW == 9.9
    assert A.shipped_params() == before


def test_group_folds_do_not_leak_clips() -> None:
    data = A.build_dataset(n_jitter=1)
    for train, test in A.group_folds(data, 5):
        assert not {data[i]["group"] for i in train} & {data[i]["group"] for i in test}
        assert test


def test_quick_run_produces_report(tmp_path) -> None:
    res = A.run(n_jitter=1, trials=10, folds=5, workers=1, repeats=2, bench=False, out_dir=str(tmp_path))
    assert res["cv"]["summary"]["shipped"]["f1"]["mean"] > 0.8
    assert res["search"]["best_objective"] >= res["search"]["shipped_objective"]
    assert set(res["importance"]) == set(A.IMPORTANCE_FEATURES)
    assert (tmp_path / "autotune.md").read_text().startswith("# P3 autotune report")


def test_feedback_agreement_and_retune(tmp_path) -> None:
    clip = next(c for c in fixtures.seed_clips() if c.clip_id == "lethargy")
    finding = next(f for f in BehaviorAnalyzer().run(clip, MockPerception().run(clip)) if f.label == "lethargy")
    feats = {k: v for k, v in finding.evidence.items() if isinstance(v, (int, float, str, bool))}
    path = tmp_path / "fb.jsonl"
    path.write_text(json.dumps({"label": "lethargy", "correct": True, "features": feats}) + "\n"
                    + json.dumps({"label": "white_spots", "correct": True, "features": {}}) + "\n")
    ex = F.load_examples(str(path))
    assert len(ex) == 1  # visual answers are not P3's
    assert F.agreement(ex) == 1.0
    res = F.retune(ex, trials=5, out_dir=str(tmp_path))
    assert res["after"]["agreement"] >= res["before"]["agreement"]
    assert (tmp_path / "suggested_thresholds.json").exists()
