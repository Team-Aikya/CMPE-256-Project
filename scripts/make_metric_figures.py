"""Draw every model-metric figure for the report, deck and app.   python scripts/make_metric_figures.py

Inputs (each figure is skipped, with a note, when its input is missing):
  docs/metrics/recorded_metrics.json   classifier numbers recorded by P4 (provenance inside the file)
  data/ablations.json                  from scripts/run_ablations.py (measured in this repo)
  data/p3/autotune.json                from `make autotune` (measured in this repo)
  data/p4/test_predictions.npz         from `make p4-curves` (needs the disease datasets): enables the confusion
                                       matrix, ROC, precision-recall and calibration figures
Output: docs/metrics/figures/*.png and docs/metrics/figures/index.json (file -> caption and source).
"""
from __future__ import annotations

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "metrics", "figures")
BLUE, TEAL, ORANGE, RED, GREY, GREEN = "#2b6cb0", "#1f8a8a", "#dd8a2c", "#c0392b", "#8a97a6", "#3a9d5d"
plt.rcParams.update({"figure.dpi": 130, "savefig.dpi": 160, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "font.size": 10, "axes.titleweight": "bold"})
INDEX: dict[str, dict] = {}


def load(path):
    p = os.path.join(ROOT, path)
    return json.load(open(p)) if os.path.isfile(p) else None


def save(fig, name, caption, source):
    os.makedirs(OUT, exist_ok=True)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)
    INDEX[name] = {"caption": caption, "source": source}
    print("wrote", name)


REC = load("docs/metrics/recorded_metrics.json")
ABL = load("data/ablations.json")
AUTO = load("data/p3/autotune.json")
REC_SRC = "recorded by P4 (docs/metrics/recorded_metrics.json)"
ABL_SRC = "measured in this repo (scripts/run_ablations.py)"


def rows(group):
    return [r for r in (ABL or {}).get("rows", []) if r["group"] == group]


# ------------------------------------------------------------------ recorded classifier results
def fig_per_class():
    pc = REC["test_split"]["per_class"]
    names = REC["classes"]
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7.5, 4))
    w = 0.2
    for i, (key, lab, col) in enumerate([("precision", "Precision", BLUE), ("recall", "Recall", TEAL), ("f1", "F1", GREEN),
                                         ("baseline_f1", "Baseline F1 (no training)", GREY)]):
        vals = [pc[n][key] for n in names]
        bars = ax.bar(x + (i - 1.5) * w, vals, w, label=lab, color=col)
        if key in ("f1", "baseline_f1"):
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", fontsize=7)
    ax.set_xticks(x, [f"{n}\n(n={pc[n]['support']})" for n in names])
    ax.set_ylim(0, 1.1)
    ax.set_title("Held-out test: per-class precision, recall, F1", fontsize=10)
    ax.legend(ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), frameon=False)
    save(fig, "01_per_class_prf.png", "Per-class precision, recall and F1 of the HistGradientBoosting classifier on the 279 held-out fish, "
         "next to the untrained classical baseline.", REC_SRC)


def fig_model_selection():
    val = REC["validation_model_selection"]["models"]
    cv = REC["five_fold_cv_558_unique_fish_no_augmentation"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    names = list(val)
    x = np.arange(len(names))
    axes[0].bar(x - 0.18, [val[n]["macro_f1_visual"] for n in names], 0.36, color=BLUE, label="Macro-F1 (3 visual classes)")
    axes[0].bar(x + 0.18, [val[n]["top1"] for n in names], 0.36, color=TEAL, label="Top-1 accuracy")
    for i, n in enumerate(names):
        axes[0].text(i - 0.18, val[n]["macro_f1_visual"] + 0.01, f"{val[n]['macro_f1_visual']:.2f}", ha="center", fontsize=8)
        axes[0].text(i + 0.18, val[n]["top1"] + 0.01, f"{val[n]['top1']:.2f}", ha="center", fontsize=8)
    axes[0].set_xticks(x, [n.replace(" ", "\n", 1) for n in names], fontsize=8)
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title("Validation split: model families", fontsize=10)
    axes[0].legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    cn = list(cv)
    x = np.arange(len(cn))
    axes[1].bar(x - 0.18, [cv[n]["top1_mean"] for n in cn], 0.36, yerr=[cv[n]["top1_std"] for n in cn], capsize=3, color=TEAL, label="Top-1")
    axes[1].bar(x + 0.18, [cv[n]["macro_f1_mean"] for n in cn], 0.36, yerr=[cv[n]["macro_f1_std"] for n in cn], capsize=3, color=BLUE, label="Macro-F1 (4 classes)")
    axes[1].set_xticks(x, [n.replace(" (", "\n(").replace(" ", "\n", 1) if " " in n else n for n in cn], fontsize=8)
    axes[1].set_ylim(0, 1.0)
    axes[1].set_title("5-fold CV, 558 unique fish, no augmentation (mean ± std)")
    axes[1].legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    save(fig, "02_model_selection.png", "Left: three model families compared on the validation split. Right: 5-fold stratified cross-validation "
         "without augmentation, which shows the variance and the minority-class weakness when training data is scarce.", REC_SRC)


def fig_importance():
    g = REC["permutation_importance_f1_drop"]["groups"]
    labs = ["white_spots", "fin_damage", "fungus_patch"]
    data = np.array([[g[k][l] for l in labs] for k in g])
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=0.55, aspect="auto")
    ax.set_xticks(range(3), labs)
    ax.set_yticks(range(len(g)), list(g))
    ax.grid(False)
    for i in range(data.shape[0]):
        for j in range(3):
            ax.text(j, i, f"{data[i, j]:.2f}", ha="center", va="center", fontsize=8, color="white" if data[i, j] > 0.3 else "black")
    ax.add_patch(plt.Rectangle((1.5, 1.5), 1, 1, fill=False, ec=RED, lw=2))
    ax.set_title("Permutation importance (F1 drop)", fontsize=10)
    fig.text(0.02, 0.01, "Red box: fungus_patch leans on image framing (all its images come from one dataset), a shortcut.", fontsize=7.5, color=RED)
    fig.colorbar(im, ax=ax, label="F1 drop")
    fig.subplots_adjust(bottom=0.1)
    save(fig, "03_permutation_importance.png", "How much each hand-built feature group matters per label. The large 'Aspect and size' value for "
         "fungus_patch exposed a dataset shortcut (framing) rather than disease evidence.", REC_SRC)


def fig_splits():
    s = REC["splits"]
    cls = REC["classes"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    bottom = np.zeros(3)
    cols = [GREY, ORANGE, RED, GREEN]
    for c, col in zip(cls, cols):
        v = np.array([s[sp][c] for sp in ("train", "val", "test")])
        axes[0].bar(["train", "val", "test"], v, bottom=bottom, color=col, label=c)
        bottom += v
    axes[0].set_title("Images per split and class")
    axes[0].legend(fontsize=8, frameon=False)
    axes[0].set_ylabel("images (train before flip augmentation)")
    tr = [s["train"][c] for c in cls]
    axes[1].barh(cls, tr, color=cols)
    for i, v in enumerate(tr):
        axes[1].text(v + 20, i, f"{v} ({v / sum(tr):.0%})", va="center", fontsize=8)
    axes[1].set_xlim(0, max(tr) * 1.25)
    axes[1].invert_yaxis()
    axes[1].set_title("Class imbalance in training data")
    save(fig, "04_dataset_splits.png", "Leak-free 70/15/15 split by source group (2,373 / 279 / 279) and the class imbalance that motivates "
         "class-balanced training and logit-bias calibration.", REC_SRC)


def fig_before_after():
    t = REC["real_clip_false_alarm_tuning"]
    items = [("Mixkit healthy\nvisual alerts", "mixkit_healthy_visual_false_alarms"), ("Mixkit healthy\nbehavior alerts", "mixkit_healthy_behavior_false_alarms"),
             ("FHA-MTT top-down\nvisual alerts", "fha_visual_false_alarms")]
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(len(items))
    b = [t[k]["before"] for _, k in items]
    a = [t[k]["after"] for _, k in items]
    ax.bar(x - 0.19, b, 0.38, color=RED, label="before real-clip guards")
    ax.bar(x + 0.19, a, 0.38, color=GREEN, label="after")
    for i, (bv, av) in enumerate(zip(b, a)):
        ax.text(i - 0.19, bv + 6, str(bv), ha="center", fontsize=9)
        ax.text(i + 0.19, av + 6, str(av), ha="center", fontsize=9)
    ax.set_xticks(x, [n for n, _ in items])
    ax.set_ylabel("false alarms (count)")
    ax.set_title("False-alarm reduction from real-clip calibration")
    ax.legend(frameon=False)
    save(fig, "05_false_alarm_reduction.png", "Alerts raised on footage that should be clean, before and after the P3 and P4 real-clip guards.", REC_SRC)


# ------------------------------------------------------------------ measured ablations
def fig_stage_ablation():
    r = rows("stages")
    if not r:
        return
    names = [x["name"] for x in r]
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.8))
    for ax, key, title, col in [(axes[0], "seed_f1", "Seed micro-F1 (10 synthetic clips)", BLUE),
                                (axes[1], "healthy_fa_per_min", "False alarms / min on 6 healthy clips", RED),
                                (axes[2], "fps_x", "Speed (video s per wall s)", TEAL)]:
        vals = [x[key] for x in r]
        if key == "fps_x":  # an all-mock run does no real work, so its speed is meaningless
            vals = [0.0 if x["real_stages"] == [] else x[key] for x in r]
        ax.bar(range(len(r)), vals, color=col)
        for i, v in enumerate(vals):
            ax.text(i, v + max(vals) * 0.02, "n/a" if (key == "fps_x" and v == 0.0) else f"{v:g}", ha="center", fontsize=8)
        ax.set_xticks(range(len(r)), names, rotation=25, ha="right", fontsize=8)
        ax.set_title(title, fontsize=9)
    save(fig, "06_stage_ablation.png", "Ablation over which pipeline stages are real. Making P3 real costs one seed label (erratic swimming) and "
         "adds false alarms on real clips; P4 adds none after the guards.", ABL_SRC)


def fig_duration():
    r = rows("duration")
    if not r:
        return
    x = [float(a["name"]) for a in r]
    fig, ax = plt.subplots(figsize=(6.8, 4))
    ax.plot(x, [a["seed_f1"] for a in r], "o-", color=BLUE, label="seed micro-F1")
    ax.set_xlabel("MIN_TRACK_DURATION_S (tracks shorter than this are ignored)")
    ax.set_ylabel("seed micro-F1", color=BLUE)
    ax.set_ylim(0.5, 1.02)
    ax2 = ax.twinx()
    ax2.plot(x, [a["healthy_fa_per_min"] for a in r], "s--", color=RED, label="false alarms / min (healthy real)")
    ax2.set_ylabel("false alarms per minute", color=RED)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax.axvline(8.0, color=GREY, ls=":", lw=1)
    ax.text(8.15, 1.0, "shipped = 8 s", fontsize=8, color=GREY)
    ax.set_title("Track-length gate: recall vs false alarms", fontsize=10)
    save(fig, "07_duration_tradeoff.png", "A longer minimum track length removes false alarms from tracker fragments on real clips but "
         "eventually drops genuine short tracks.", ABL_SRC)


def fig_conf():
    r = rows("conf")
    if not r:
        return
    x = [float(a["name"]) for a in r]
    fig, ax = plt.subplots(figsize=(6.8, 4))
    ax.plot(x, [a["seed_recall"] for a in r], "o-", color=TEAL, label="seed recall")
    ax.plot(x, [a["seed_precision"] for a in r], "o-", color=BLUE, label="seed precision")
    ax.set_xlabel("ALERT_MIN_CONF (minimum confidence to report)")
    ax.set_ylim(0, 1.05)
    ax2 = ax.twinx()
    ax2.plot(x, [a["healthy_fa_per_min"] for a in r], "s--", color=RED, label="false alarms / min")
    ax2.set_ylabel("false alarms per minute", color=RED)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, frameon=False, loc="lower left")
    ax.set_title("Tuning the alert confidence threshold")
    save(fig, "08_confidence_threshold.png", "Raising the reporting threshold trades recall on seed clips for fewer false alarms.", ABL_SRC)


def fig_p4_guards():
    r = rows("p4guards")
    if not r:
        return
    fig, ax = plt.subplots(figsize=(8.5, 4))
    names = [x["name"] for x in r]
    ax.bar(range(len(r)), [x["visual_alerts_real"] for x in r], color=ORANGE)
    for i, x in enumerate(r):
        ax.text(i, x["visual_alerts_real"] + 0.5, str(x["visual_alerts_real"]), ha="center", fontsize=8)
    ax.set_xticks(range(len(r)), names, rotation=25, ha="right", fontsize=8)
    ax.set_ylabel("visual alerts on 16 real clips")
    ax.set_title("P4 real-clip guards: visual alerts on footage with no known disease")
    save(fig, "09_p4_guards.png", "Visual alerts raised on the 16 real clips (none known to show disease) under different P4 guard settings.", ABL_SRC)


def fig_view():
    r = rows("view")
    if not r:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    names = [x["name"] for x in r]
    x = np.arange(len(r))
    ax.bar(x - 0.18, [a["fha_alerts"] for a in r], 0.36, color=BLUE, label="all alerts")
    ax.bar(x + 0.18, [a["fha_depth_alerts"] for a in r], 0.36, color=RED, label="surface / bottom alerts")
    for i, a in enumerate(r):
        ax.text(i - 0.18, a["fha_alerts"] + 0.3, str(a["fha_alerts"]), ha="center")
        ax.text(i + 0.18, a["fha_depth_alerts"] + 0.3, str(a["fha_depth_alerts"]), ha="center")
    ax.set_xticks(x, names)
    ax.set_ylabel("alerts on the 10 top-down clips")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("View-awareness: depth rules cannot work from above", fontsize=10)
    save(fig, "10_view_awareness.png", "Surface-gasping and bottom-sitting need a side view; from a top-down camera they are meaningless, "
         "so P3 disables them for top-down clips. Without that, 15 impossible depth alerts appear.", ABL_SRC)


# ------------------------------------------------------------------ P3 tuning
def fig_autotune():
    if not AUTO:
        return
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.9))
    imp = AUTO["importance"]
    names = sorted(imp, key=lambda k: imp[k]["mean_drop"], reverse=True)
    axes[0].barh(names, [imp[n]["mean_drop"] for n in names], xerr=[imp[n]["std"] for n in names], color=BLUE, capsize=2)
    axes[0].invert_yaxis()
    axes[0].set_title("Behavior features: permutation importance", fontsize=9)
    axes[0].set_xlabel("F1 drop")
    s = AUTO["cv"]["summary"]
    keys = ["precision", "recall", "f1"]
    x = np.arange(3)
    def val(d, k):
        v = d[k]
        return v["mean"] if isinstance(v, dict) else v
    axes[1].bar(x - 0.18, [val(s["shipped"], k) for k in keys], 0.36, color=GREY, label="shipped thresholds")
    axes[1].bar(x + 0.18, [val(s["tuned"], k) for k in keys], 0.36, color=GREEN, label="tuned on train folds")
    axes[1].set_xticks(x, keys)
    axes[1].set_ylim(0, 1.1)
    axes[1].set_title(f"{AUTO['cv']['k']}-fold CV grouped by clip", fontsize=9)
    axes[1].legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    b = AUTO["bench"]
    axes[2].bar(["1 core", f"{b['workers']} cores"], [b["serial_s"], b["parallel_s"]], color=[GREY, TEAL])
    axes[2].set_ylabel("seconds for 2,000 candidates")
    axes[2].set_title(f"HPC speed-up {b['speedup']:.1f}x", fontsize=9)
    save(fig, "11_p3_autotune.png", "P3 rule tuning: permutation importance of motion features, 5-fold grouped cross-validation of shipped vs tuned "
         "thresholds, and parallel search speed-up.", "measured in this repo (make autotune)")


# ------------------------------------------------------------------ optional: needs the disease datasets
def fig_prediction_curves():
    p = os.path.join(ROOT, "data", "p4", "test_predictions.npz")
    if not os.path.isfile(p):
        print("skip confusion/ROC/PR/calibration: data/p4/test_predictions.npz not found (run `make p4-curves` where the datasets exist)")
        return
    from sklearn.metrics import auc, confusion_matrix, precision_recall_curve, roc_curve
    d = np.load(p, allow_pickle=True)
    y, prob, names = d["y_true"], d["prob"], [str(n) for n in d["classes"]]  # prob: (n, n_classes) one-vs-rest scores
    pred = prob.argmax(1)
    cm = confusion_matrix(y, pred, labels=range(len(names)))
    fig, ax = plt.subplots(figsize=(5.4, 4.6))
    ax.imshow(cm / cm.sum(1, keepdims=True).clip(min=1), cmap="Blues", vmin=0, vmax=1)
    ax.grid(False)
    ax.set_xticks(range(len(names)), names, rotation=25, ha="right")
    ax.set_yticks(range(len(names)), names)
    for i in range(len(names)):
        for j in range(len(names)):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="white" if cm[i, j] / max(cm[i].sum(), 1) > 0.5 else "black")
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title("Confusion matrix (counts; colour = row-normalised)")
    save(fig, "12_confusion_matrix.png", "Confusion matrix on the held-out test split.", "recomputed from data/p4/test_predictions.npz")
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.9))
    for i, n in enumerate(names):
        t = (y == i).astype(int)
        fpr, tpr, _ = roc_curve(t, prob[:, i])
        axes[0].plot(fpr, tpr, label=f"{n} (AUC {auc(fpr, tpr):.2f})")
        pr, rc, _ = precision_recall_curve(t, prob[:, i])
        axes[1].plot(rc, pr, label=f"{n} (AP {-np.trapezoid(pr, rc):.2f})")
        bins = np.linspace(0, 1, 11)
        idx = np.digitize(prob[:, i], bins) - 1
        xs, ys = [], []
        for b in range(10):
            m = idx == b
            if m.sum() >= 5:
                xs.append(prob[m, i].mean())
                ys.append(t[m].mean())
        axes[2].plot(xs, ys, "o-", label=n)
    axes[0].plot([0, 1], [0, 1], ":", color=GREY)
    axes[2].plot([0, 1], [0, 1], ":", color=GREY)
    axes[0].set(title="ROC (one-vs-rest)", xlabel="false positive rate", ylabel="true positive rate")
    axes[1].set(title="Precision-recall", xlabel="recall", ylabel="precision")
    axes[2].set(title="Calibration (reliability)", xlabel="mean predicted probability", ylabel="observed frequency")
    for a in axes:
        a.legend(fontsize=7, frameon=False)
    save(fig, "13_roc_pr_calibration.png", "ROC, precision-recall and calibration curves per class on the held-out test split.",
         "recomputed from data/p4/test_predictions.npz")


def main():
    if REC:
        for f in (fig_per_class, fig_model_selection, fig_importance, fig_splits, fig_before_after):
            f()
    for f in (fig_stage_ablation, fig_duration, fig_conf, fig_p4_guards, fig_view, fig_autotune, fig_prediction_curves):
        f()
    json.dump(INDEX, open(os.path.join(OUT, "index.json"), "w"), indent=1)
    print(f"{len(INDEX)} figures in docs/metrics/figures/")


if __name__ == "__main__":
    main()
