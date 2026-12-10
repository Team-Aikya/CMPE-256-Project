"""Write every metric, ablation and figure to TensorBoard.   python scripts/log_tensorboard.py  ->  make tensorboard
Reads the same files as scripts/make_metric_figures.py (recorded classifier metrics, ablations, P3 tuning) plus, when
present, data/p4/train_metrics.json from a real retrain. Logs go to runs/aquawatch/ (gitignored); view with
    .venv/bin/tensorboard --logdir runs
Tabs: Scalars (sweeps and per-class metrics), Images (all figures), Text (what each number is), HParams (ablation runs).
"""
import glob
import json
import os

import matplotlib.image as mpimg
import numpy as np
from tensorboardX import SummaryWriter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "runs", "aquawatch")


def load(path):
    p = os.path.join(ROOT, path)
    return json.load(open(p)) if os.path.isfile(p) else None


def main():
    os.makedirs(LOG, exist_ok=True)
    w = SummaryWriter(LOG)
    rec, abl, auto, tm = (load("docs/metrics/recorded_metrics.json"), load("data/ablations.json"),
                          load("data/p3/autotune.json"), load("data/p4/train_metrics.json"))
    if rec:
        for i, c in enumerate(rec["classes"]):
            pc = rec["test_split"]["per_class"][c]
            for k in ("precision", "recall", "f1"):
                w.add_scalar(f"p4_test/{c}/{k}", pc[k], 0)
            w.add_scalar(f"p4_test/{c}/baseline_f1", pc["baseline_f1"], 0)
        w.add_scalar("p4_test/macro_f1_4class", rec["test_split"]["macro_f1_4class"]["model"], 0)
        w.add_scalar("p4_test/top1_accuracy", rec["test_split"]["top1_accuracy"]["model"], 0)
        for step, (name, v) in enumerate(rec["validation_model_selection"]["models"].items()):
            w.add_scalar("p4_model_selection/val_macro_f1_visual", v["macro_f1_visual"], step)
            w.add_scalar("p4_model_selection/val_top1", v["top1"], step)
        w.add_text("p4/provenance", rec["_provenance"], 0)
    if tm:  # a real retrain on this machine
        w.add_scalar("p4_retrain/test_macro_f1_4class", tm["test_macro_f1_4class"], 0)
        for name, c in tm.get("val_candidates", {}).items():
            w.add_scalar(f"p4_retrain/val_macro_f1_visual/{name}", c["val_macro_f1_visual"], 0)
    if abl:
        sweeps = {"duration": "MIN_TRACK_DURATION_S", "conf": "ALERT_MIN_CONF"}
        for r in abl["rows"]:
            if r["group"] in sweeps:
                x = float(r["name"])
                step = int(round(x * 100))  # TensorBoard steps are ints: 0.35 -> 35, 8 s -> 800
                for k in ("seed_f1", "seed_precision", "seed_recall", "healthy_fa_per_min", "healthy_clean"):
                    w.add_scalar(f"ablation_{sweeps[r['group']]}/{k}", r[k], step)
        for r in abl["rows"]:
            hp = {"group": r["group"], "config": r["name"], "stages": ",".join(r["real_stages"]) or "mock"}
            w.add_hparams(hp, {"hparam/seed_f1": r["seed_f1"], "hparam/healthy_fa_per_min": r["healthy_fa_per_min"],
                               "hparam/healthy_clean": r["healthy_clean"], "hparam/visual_alerts_real": r["visual_alerts_real"]},
                          name=f"{r['group']}__{r['name']}".replace(" ", "_"))
    if auto:
        for step, (k, v) in enumerate(sorted(auto["importance"].items(), key=lambda kv: -kv[1]["mean_drop"])):
            w.add_scalar(f"p3_permutation_importance/{k}", v["mean_drop"], 0)
        for f in auto["cv"]["folds"]:
            w.add_scalar("p3_cv/shipped_f1", f["shipped"]["f1"], f["fold"])
            w.add_scalar("p3_cv/tuned_f1", f["tuned"]["f1"], f["fold"])
        w.add_scalar("p3_hpc/speedup", auto["bench"]["speedup"], 0)
    for png in sorted(glob.glob(os.path.join(ROOT, "docs", "metrics", "figures", "*.png"))):
        img = mpimg.imread(png)[..., :3]
        w.add_image("figures/" + os.path.basename(png)[:-4], np.transpose(img, (2, 0, 1)), 0)
    notes = os.path.join(ROOT, "docs", "metrics", "README.md")
    if os.path.isfile(notes):
        w.add_text("about/metrics_guide", open(notes, encoding="utf-8").read(), 0)
    w.close()
    print("wrote", os.path.relpath(LOG, ROOT), "-> run: .venv/bin/tensorboard --logdir runs")


if __name__ == "__main__":
    main()
