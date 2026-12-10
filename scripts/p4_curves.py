"""Score the held-out test split with the trained disease model and save every prediction.
   python scripts/p4_curves.py [--test-dir data/p4/test] [--out data/p4/test_predictions.npz]
Needs the prepared dataset (see docs/RETRAIN.md) and p4/weights/model.joblib. The saved file feeds the confusion
matrix, ROC, precision-recall and calibration figures in scripts/make_metric_figures.py (`make metrics`).
Columns of `prob`: healthy (= 1 - strongest visual probability), white_spots, fin_damage, fungus_patch.
"""
import argparse
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core.labels import VISUAL_LABELS  # noqa: E402
from p4.class_map import TARGET_CLASSES  # noqa: E402
from p4.model import ModelClassifier  # noqa: E402

EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-dir", default="data/p4/test")
    ap.add_argument("--out", default="data/p4/test_predictions.npz")
    a = ap.parse_args()
    clf = ModelClassifier()
    y, prob, files = [], [], []
    for ci, cls in enumerate(TARGET_CLASSES):
        d = os.path.join(a.test_dir, cls)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if os.path.splitext(f)[1].lower() not in EXTS:
                continue
            img = cv2.imread(os.path.join(d, f))
            if img is None or img.size == 0:
                continue
            p = clf.predict(img)
            vis = [float(p.get(l, 0.0)) for l in VISUAL_LABELS]
            row = {"healthy": 1.0 - max(vis)}
            row.update(dict(zip(VISUAL_LABELS, vis)))
            prob.append([row[c] for c in TARGET_CLASSES])
            y.append(ci)
            files.append(f"{cls}/{f}")
    if not y:
        sys.exit(f"no test images found under {a.test_dir}; see docs/RETRAIN.md")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    np.savez(a.out, y_true=np.array(y), prob=np.array(prob), classes=np.array(TARGET_CLASSES), files=np.array(files))
    print(f"scored {len(y)} images -> {a.out}")


if __name__ == "__main__":
    main()
