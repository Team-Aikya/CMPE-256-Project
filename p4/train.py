"""Training script for P4 visual disease classifier (P4-04).

Reads prepared splits from `data/p4/{train,val,test}/{healthy,white_spots,fin_damage,fungus_patch}/`,
extracts features via `p4.model.extract_features` (with horizontal-flip augmentation on train),
trains independent per-label binary scikit-learn classifiers with sigmoid probabilities,
selects the best model family and calibrates per-label logit bias on `val`,
saves weights to `p4/weights/model.joblib` and held-out metrics to `data/p4/train_metrics.json`.

Usage:
    python -m p4.train
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from core.labels import VISUAL_LABELS
from p4.class_map import TARGET_CLASSES
from p4.model import DEFAULT_WEIGHTS_PATH, _prob_with_bias, extract_features

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _load_split(
    split_dir: Path, augment_flip: bool = False
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    xs: list[np.ndarray] = []
    ys: list[list[int]] = []
    cls_names: list[str] = []

    for cls in TARGET_CLASSES:
        d = split_dir / cls
        if not d.is_dir():
            continue
        target_vec = [1 if cls == lbl else 0 for lbl in VISUAL_LABELS]
        for p in sorted(d.iterdir()):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
                continue
            img = cv2.imread(str(p))
            if img is None or img.size == 0:
                continue
            xs.append(extract_features(img))
            ys.append(target_vec)
            cls_names.append(cls)
            if augment_flip:
                xs.append(extract_features(cv2.flip(img, 1)))
                ys.append(target_vec)
                cls_names.append(cls)

    if not xs:
        raise RuntimeError(f"No readable images found in '{split_dir}'. Run `python -m p4.data_prep` first.")
    return np.vstack(xs).astype(np.float32), np.array(ys, dtype=np.int32), cls_names


def _binary_prf(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float, float]:
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    return p, r, f1


def _tune_logit_bias(y_true: np.ndarray, raw_probs: np.ndarray) -> tuple[float, float]:
    """Find logit shift in [-2.0, 2.0] that maximizes binary F1 at threshold 0.5 on val."""
    best_bias = 0.0
    best_f1 = -1.0
    for bias in np.linspace(-2.0, 2.0, 41):
        adj = np.array([_prob_with_bias(float(p), float(bias)) for p in raw_probs])
        preds = (adj >= 0.5).astype(np.int32)
        _, _, f1 = _binary_prf(y_true, preds)
        # Small preference for bias closer to 0 on ties
        if f1 > best_f1 + 1e-6 or (abs(f1 - best_f1) <= 1e-6 and abs(bias) < abs(best_bias)):
            best_f1 = f1
            best_bias = float(round(bias, 3))
    return best_bias, best_f1


def _candidate_builders(seed: int, fast: bool) -> dict[str, Any]:
    if fast:
        return {
            "logreg": lambda: Pipeline(
                [
                    ("scaler", StandardScaler()),
                    ("clf", LogisticRegression(C=0.5, class_weight="balanced", max_iter=500, random_state=seed)),
                ]
            )
        }
    return {
        "logreg": lambda: Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(C=0.2, class_weight="balanced", max_iter=1000, random_state=seed)),
            ]
        ),
        "rbf_svc": lambda: Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    CalibratedClassifierCV(
                        SVC(C=2.0, kernel="rbf", class_weight="balanced", random_state=seed),
                        cv=3,
                    ),
                ),
            ]
        ),
        "hgb": lambda: HistGradientBoostingClassifier(
            max_iter=200,
            max_depth=6,
            learning_rate=0.06,
            l2_regularization=1.0,
            class_weight="balanced",
            random_state=seed,
        ),
    }


def _evaluate_split(
    models: dict[str, Any],
    biases: dict[str, float],
    X: np.ndarray,
    Y: np.ndarray,
    cls_names: list[str],
) -> dict[str, Any]:
    probs_mat = np.zeros((X.shape[0], len(VISUAL_LABELS)), dtype=np.float32)
    for j, lbl in enumerate(VISUAL_LABELS):
        raw = models[lbl].predict_proba(X)[:, 1]
        b = biases.get(lbl, 0.0)
        probs_mat[:, j] = np.array([_prob_with_bias(float(p), b) for p in raw], dtype=np.float32)

    per_class: dict[str, dict[str, float | int]] = {}
    for j, lbl in enumerate(VISUAL_LABELS):
        pred_j = (probs_mat[:, j] >= 0.5).astype(np.int32)
        p, r, f1 = _binary_prf(Y[:, j], pred_j)
        per_class[lbl] = {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "support": int(Y[:, j].sum()),
        }

    # Healthy = all visual probabilities < 0.5
    true_h = (Y.sum(axis=1) == 0).astype(np.int32)
    pred_h = ((probs_mat >= 0.5).sum(axis=1) == 0).astype(np.int32)
    ph, rh, f1h = _binary_prf(true_h, pred_h)
    per_class["healthy"] = {
        "precision": round(ph, 4),
        "recall": round(rh, 4),
        "f1": round(f1h, 4),
        "support": int(true_h.sum()),
    }

    # Top-1 4-class accuracy
    top_correct = 0
    for i, true_cls in enumerate(cls_names):
        best_j = int(np.argmax(probs_mat[i]))
        pred_cls = VISUAL_LABELS[best_j] if probs_mat[i, best_j] >= 0.5 else "healthy"
        if pred_cls == true_cls:
            top_correct += 1

    active_vis = [l for l in VISUAL_LABELS if per_class[l]["support"] > 0]
    active_all = [c for c in TARGET_CLASSES if per_class[c]["support"] > 0]
    macro_vis = sum(per_class[l]["f1"] for l in active_vis) / len(active_vis) if active_vis else 0.0
    macro_all = sum(per_class[c]["f1"] for c in active_all) / len(active_all) if active_all else 0.0
    return {
        "n_images": int(X.shape[0]),
        "top1_accuracy": round(top_correct / max(len(cls_names), 1), 4),
        "macro_f1_4class": round(macro_all, 4),
        "macro_f1_visual": round(macro_vis, 4),
        "per_class": per_class,
    }


def train_and_save(
    data_dir: Path | str = Path("data/p4"),
    weights_out: Path | str = DEFAULT_WEIGHTS_PATH,
    metrics_out: Path | str = Path("data/p4/train_metrics.json"),
    seed: int = 42,
    fast: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    root = Path(data_dir)
    print(f"[p4.train] Loading features from {root} ...")
    X_train, Y_train, _ = _load_split(root / "train", augment_flip=not fast)
    X_val, Y_val, val_names = _load_split(root / "val", augment_flip=False)
    X_test, Y_test, test_names = _load_split(root / "test", augment_flip=False)
    print(
        f"[p4.train] Features ready: train={X_train.shape}, val={X_val.shape}, test={X_test.shape} "
        f"({time.perf_counter() - t0:.1f}s)"
    )

    builders = _candidate_builders(seed=seed, fast=fast)
    candidates_val: dict[str, dict[str, Any]] = {}
    best_name = ""
    best_val_f1 = -1.0
    best_models: dict[str, Any] = {}
    best_biases: dict[str, float] = {}

    for name, make_clf in builders.items():
        tc = time.perf_counter()
        models: dict[str, Any] = {}
        biases: dict[str, float] = {}
        for j, lbl in enumerate(VISUAL_LABELS):
            clf = make_clf()
            clf.fit(X_train, Y_train[:, j])
            val_raw = clf.predict_proba(X_val)[:, 1]
            bias, _ = _tune_logit_bias(Y_val[:, j], val_raw)
            models[lbl] = clf
            biases[lbl] = bias

        val_metrics = _evaluate_split(models, biases, X_val, Y_val, val_names)
        candidates_val[name] = {
            "val_macro_f1_visual": val_metrics["macro_f1_visual"],
            "val_macro_f1_4class": val_metrics["macro_f1_4class"],
            "val_top1_accuracy": val_metrics["top1_accuracy"],
            "logit_bias": biases,
            "train_seconds": round(time.perf_counter() - tc, 2),
        }
        print(
            f"[p4.train] Candidate '{name}': val_macro_f1_visual={val_metrics['macro_f1_visual']:.3f}, "
            f"val_macro_f1_4class={val_metrics['macro_f1_4class']:.3f}, "
            f"val_top1={val_metrics['top1_accuracy']:.3f} ({candidates_val[name]['train_seconds']}s)"
        )
        if val_metrics["macro_f1_visual"] > best_val_f1:
            best_val_f1 = val_metrics["macro_f1_visual"]
            best_name = name
            best_models = models
            best_biases = biases

    val_final = _evaluate_split(best_models, best_biases, X_val, Y_val, val_names)
    test_final = _evaluate_split(best_models, best_biases, X_test, Y_test, test_names)

    w_path = Path(weights_out)
    w_path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "schema": "p4.sklearn.multilabel.v1",
        "model_family": best_name,
        "feature_dim": int(X_train.shape[1]),
        "labels": list(VISUAL_LABELS),
        "models": best_models,
        "logit_bias": best_biases,
    }
    joblib.dump(bundle, w_path, compress=3)

    metrics = {
        "model_family": best_name,
        "feature_dim": int(X_train.shape[1]),
        "weights_path": str(w_path),
        "weights_size_mb": round(w_path.stat().st_size / (1024 * 1024), 3),
        "train_samples": int(X_train.shape[0]),
        "val_samples": int(X_val.shape[0]),
        "test_samples": int(X_test.shape[0]),
        "logit_bias": best_biases,
        "val_candidates": candidates_val,
        "val": val_final,
        "test": test_final,
        "test_macro_f1_visual": test_final["macro_f1_visual"],
        "test_macro_f1_4class": test_final["macro_f1_4class"],
        "total_seconds": round(time.perf_counter() - t0, 2),
    }

    m_path = Path(metrics_out)
    m_path.parent.mkdir(parents=True, exist_ok=True)
    m_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    print(
        f"\n[p4.train] Selected '{best_name}' -> saved {w_path} ({metrics['weights_size_mb']} MB)\n"
        f"[p4.train] TEST metrics: macro_f1_visual={test_final['macro_f1_visual']:.3f}, "
        f"macro_f1_4class={test_final['macro_f1_4class']:.3f}, top1={test_final['top1_accuracy']:.3f}\n"
        f"[p4.train] Wrote {m_path}"
    )
    return metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train P4 multi-label visual disease classifier.")
    parser.add_argument("--data-dir", default="data/p4", help="Prepared dataset directory")
    parser.add_argument("--weights-out", default=str(DEFAULT_WEIGHTS_PATH), help="Output weights path")
    parser.add_argument("--metrics-out", default="data/p4/train_metrics.json", help="Output metrics JSON path")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--fast", action="store_true", help="Fast mode (logreg only, no flip aug)")
    args = parser.parse_args(argv)
    train_and_save(
        data_dir=Path(args.data_dir),
        weights_out=Path(args.weights_out),
        metrics_out=Path(args.metrics_out),
        seed=args.seed,
        fast=args.fast,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

