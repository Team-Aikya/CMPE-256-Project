"""The "Model & metrics" tab: its content is non-empty and every figure it names is one the figure script can draw."""
import os
import re

from p1 import model_info

ROOT = model_info.ROOT


def test_rows_are_complete():
    for rows in (model_info.IO_ROWS, model_info.METRIC_ROWS, model_info.PARAM_ROWS):
        assert rows
        assert all(all(str(c).strip() for c in r) for r in rows)
    assert {"Loss function", "Output activation", "Normalization", "Augmentation"} <= {r[0] for r in model_info.PARAM_ROWS}


def test_every_named_figure_is_produced_by_the_script():
    src = open(os.path.join(ROOT, "scripts", "make_metric_figures.py"), encoding="utf-8").read()
    produced = set(re.findall(r'"(\d\d_[a-z0-9_]+\.png)"', src))
    named = set(model_info.CLASSIFIER_FIGURES) | {r[2] for r in model_info.EXPERIMENT_ROWS}
    assert named <= produced, named - produced


def test_recorded_metrics_file_is_consistent():
    import json
    d = json.load(open(os.path.join(ROOT, "docs", "metrics", "recorded_metrics.json"), encoding="utf-8"))
    for split in ("train", "val", "test"):
        assert set(d["splits"][split]) == set(d["classes"])
    assert sum(d["splits"]["train"].values()) == d["training_volume_effect"]["train_before_flip"]
    assert sum(d["splits"]["test"].values()) == d["test_split"]["n"]
    pc = d["test_split"]["per_class"]
    assert sum(v["support"] for v in pc.values()) == d["test_split"]["n"]
    macro = sum(v["f1"] for v in pc.values()) / len(pc)
    assert abs(macro - d["test_split"]["macro_f1_4class"]["model"]) < 0.005
