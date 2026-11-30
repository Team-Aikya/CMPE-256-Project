"""Held-out image evaluation for P4 visual disease classifiers (P4-06).

Evaluates BaselineClassifier and (when weights exist) ModelClassifier on `data/p4/test`,
computing per-class precision/recall/F1, a 4-class confusion matrix, and a side-by-side
baseline vs. model comparison table written to `data/p4/classifier.md`.

Usage:
    python -m p4.eval_classifier
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import cv2

from core.labels import VISUAL_LABELS
from p4 import config as C
from p4.baseline import BaselineClassifier
from p4.class_map import TARGET_CLASSES

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _predict_top_class(probs: dict[str, float], thresh: float) -> str:
    best_lbl = max(VISUAL_LABELS, key=lambda l: probs.get(l, 0.0))
    if probs.get(best_lbl, 0.0) >= thresh:
        return best_lbl
    return "healthy"


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return p, r, f1


def evaluate_backend(
    backend: Any,
    test_root: Path,
    thresh: float = C.CROP_POSITIVE_THRESH,
) -> dict[str, Any]:
    y_true: list[str] = []
    y_pred_top: list[str] = []
    # Binary per-class counts for each of TARGET_CLASSES
    tp = {c: 0 for c in TARGET_CLASSES}
    fp = {c: 0 for c in TARGET_CLASSES}
    fn = {c: 0 for c in TARGET_CLASSES}
    support = {c: 0 for c in TARGET_CLASSES}
    conf: dict[str, dict[str, int]] = {
        t: {p: 0 for p in TARGET_CLASSES} for t in TARGET_CLASSES
    }

    for cls in TARGET_CLASSES:
        cls_dir = test_root / cls
        if not cls_dir.is_dir():
            continue
        for img_path in sorted(cls_dir.iterdir()):
            if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
                continue
            img = cv2.imread(str(img_path))
            if img is None or img.size == 0:
                continue
            probs = backend.predict(img)
            pred_top = _predict_top_class(probs, thresh=thresh)

            y_true.append(cls)
            y_pred_top.append(pred_top)
            support[cls] += 1
            conf[cls][pred_top] += 1

            # Multi-label binary evaluation per visual label + healthy (= no visual label >= thresh)
            pos_visual = {lbl for lbl in VISUAL_LABELS if probs.get(lbl, 0.0) >= thresh}
            for lbl in VISUAL_LABELS:
                is_true = cls == lbl
                is_pred = lbl in pos_visual
                if is_true and is_pred:
                    tp[lbl] += 1
                elif not is_true and is_pred:
                    fp[lbl] += 1
                elif is_true and not is_pred:
                    fn[lbl] += 1
            is_true_h = cls == "healthy"
            is_pred_h = len(pos_visual) == 0
            if is_true_h and is_pred_h:
                tp["healthy"] += 1
            elif not is_true_h and is_pred_h:
                fp["healthy"] += 1
            elif is_true_h and not is_pred_h:
                fn["healthy"] += 1

    per_class: dict[str, dict[str, float | int]] = {}
    for c in TARGET_CLASSES:
        p, r, f1 = _prf(tp[c], fp[c], fn[c])
        per_class[c] = {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "support": support[c],
        }

    active_all = [c for c in TARGET_CLASSES if support[c] > 0]
    active_vis = [c for c in VISUAL_LABELS if support[c] > 0]
    macro_f1_all = (
        sum(per_class[c]["f1"] for c in active_all) / len(active_all) if active_all else 0.0
    )
    macro_f1_vis = (
        sum(per_class[c]["f1"] for c in active_vis) / len(active_vis) if active_vis else 0.0
    )
    top1_acc = (
        sum(1 for t, p in zip(y_true, y_pred_top) if t == p) / len(y_true) if y_true else 0.0
    )
    return {
        "n_images": len(y_true),
        "top1_accuracy": round(top1_acc, 4),
        "macro_f1_4class": round(macro_f1_all, 4),
        "macro_f1_visual": round(macro_f1_vis, 4),
        "per_class": per_class,
        "confusion": conf,
    }


def _format_confusion(conf: dict[str, dict[str, int]]) -> list[str]:
    header = "| true \\ pred | " + " | ".join(TARGET_CLASSES) + " |"
    sep = "|---|" + "|".join(["---:" for _ in TARGET_CLASSES]) + "|"
    lines = [header, sep]
    for t in TARGET_CLASSES:
        row = " | ".join(str(conf[t][p]) for p in TARGET_CLASSES)
        lines.append(f"| `{t}` | {row} |")
    return lines


def _format_per_class(per_class: dict[str, dict[str, float | int]]) -> list[str]:
    lines = [
        "| class | support | precision | recall | F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    for c in TARGET_CLASSES:
        m = per_class[c]
        lines.append(
            f"| `{c}` | {m['support']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |"
        )
    return lines


def run_eval(
    test_root: Path = Path("data/p4/test"),
    out_md: Path = Path("data/p4/classifier.md"),
    thresh: float = C.CROP_POSITIVE_THRESH,
) -> Path:
    if not test_root.is_dir():
        raise FileNotFoundError(
            f"Test split directory '{test_root}' not found. Run `python -m p4.data_prep` first."
        )

    base_res = evaluate_backend(BaselineClassifier(), test_root, thresh=thresh)

    model_res: dict[str, Any] | None = None
    model_note = "ModelClassifier not available or weights missing."
    try:
        from p4.model import ModelClassifier

        m_clf = ModelClassifier()
        if hasattr(m_clf, "ensure_loaded"):
            m_clf.ensure_loaded()
        model_res = evaluate_backend(m_clf, test_root, thresh=thresh)
        model_note = "Loaded trained weights from `p4/weights/`."
    except (ImportError, FileNotFoundError) as exc:
        model_note = f"Not evaluated ({exc})."

    md: list[str] = [
        "# P4 Classifier Evaluation (`data/p4/test`)",
        "",
        f"- Test images evaluated: **{base_res['n_images']}**",
        f"- Positive probability threshold: `{thresh}`",
        f"- Trained model status: {model_note}",
        "",
        "## Baseline vs. Trained Model Comparison",
        "",
        "| metric | BaselineClassifier | ModelClassifier |",
        "|---|---:|---:|",
    ]

    def _fmt(res: dict[str, Any] | None, key: str) -> str:
        return f"{res[key]:.3f}" if res is not None else "N/A"

    md.append(f"| Top-1 Accuracy (4-class) | {_fmt(base_res, 'top1_accuracy')} | {_fmt(model_res, 'top1_accuracy')} |")
    md.append(f"| Macro F1 (4-class) | {_fmt(base_res, 'macro_f1_4class')} | {_fmt(model_res, 'macro_f1_4class')} |")
    md.append(f"| Macro F1 (3 visual classes) | {_fmt(base_res, 'macro_f1_visual')} | {_fmt(model_res, 'macro_f1_visual')} |")
    for c in TARGET_CLASSES:
        bf1 = f"{base_res['per_class'][c]['f1']:.3f}"
        mf1 = f"{model_res['per_class'][c]['f1']:.3f}" if model_res is not None else "N/A"
        md.append(f"| F1 `{c}` | {bf1} | {mf1} |")

    md += ["", "## BaselineClassifier — Per-Class Metrics", ""]
    md += _format_per_class(base_res["per_class"])
    md += ["", "### BaselineClassifier — Confusion Matrix (Top-1)", ""]
    md += _format_confusion(base_res["confusion"])

    if model_res is not None:
        md += ["", "## ModelClassifier — Per-Class Metrics", ""]
        md += _format_per_class(model_res["per_class"])
        md += ["", "### ModelClassifier — Confusion Matrix (Top-1)", ""]
        md += _format_confusion(model_res["confusion"])

    out_md.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(md) + "\n"
    out_md.write_text(text, encoding="utf-8")
    print(text)
    print(f"Wrote {out_md}")
    return out_md


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate P4 visual disease classifiers on data/p4/test.")
    parser.add_argument("--test-dir", default="data/p4/test", help="Held-out test split directory")
    parser.add_argument("--out", default="data/p4/classifier.md", help="Output markdown report path")
    parser.add_argument("--thresh", type=float, default=C.CROP_POSITIVE_THRESH, help="Positive threshold")
    args = parser.parse_args(argv)
    run_eval(test_root=Path(args.test_dir), out_md=Path(args.out), thresh=args.thresh)
    return 0


if __name__ == "__main__":
    sys.exit(main())

