# Retrain and infer

AquaWatch has two kinds of "training":

| Part | Learned from data? | How to rerun |
|---|---|---|
| Disease classifier (P4) | Yes: 790 features -> 3 boosted-tree classifiers | `make retrain` (needs the datasets, below) |
| Behavior rules (P3) | Thresholds are tuned by cross-validated random search | `make autotune` (runs anywhere, 6 s) |
| Perception (P2), recommender | No training (classical vision, catalog) | not applicable |

## Retrain the disease classifier

The disease images are **not in this repository** (size, and each source has its own license). They come from six public
datasets listed with licenses in [`p4/DATASET.md`](../p4/DATASET.md) and
[`resources/SOURCES.md`](../resources/SOURCES.md). Three of them need a free Roboflow or Kaggle account.

1. Download the six datasets into `resources/disease_images/<source_id>/`. The expected layout per source (classification
   folders or YOLO labels) and the class mapping are in `p4/DATASET.md` and `p4/class_map.py`. If your team already has
   them, copy the folder from the team Drive instead of downloading again.
2. Run everything in one command:

   ```bash
   make retrain
   ```

   which runs, in order:

   | Step | Command | Output |
   |---|---|---|
   | prepare splits | `python -m p4.data_prep` | `data/p4/{train,val,test}/<class>/` (crops, de-duplicated, group split 70/15/15, seed 42) |
   | train and select | `python -m p4.train` | `p4/weights/model.joblib`, `data/p4/train_metrics.json` (3 model families compared on val, logit-bias calibration) |
   | held-out evaluation | `python -m p4.eval_classifier` | `data/p4/classifier.md` (per-class P/R/F1, confusion matrix, baseline vs model) |
   | score every test image | `python scripts/p4_curves.py` | `data/p4/test_predictions.npz` |
   | draw figures | `python scripts/make_metric_figures.py` | `docs/metrics/figures/*.png` incl. confusion matrix, ROC, precision-recall, calibration |

   A quick check of the plumbing only: `python -m p4.train --fast` (logistic regression, no flip augmentation).
3. Infer with the new model: it is picked up automatically from `p4/weights/model.joblib`.

   ```bash
   REAL=all .venv/bin/python -m p1.cli analyze path/to/video.mp4
   .venv/bin/streamlit run p1/app.py
   ```

4. Look at the dashboards: `make tensorboard` (see [`docs/metrics/README.md`](metrics/README.md)).

If you have no datasets, the app and the CLI still work: without `model.joblib` the disease stage falls back to a classical
baseline on synthetic clips and returns nothing on real video (by design, to avoid false alarms).

## What is recorded vs measured here

The classifier results in the paper and in `docs/metrics/recorded_metrics.json` were produced by P4 on the machine that has
the datasets. They are copied, not recomputed, in this repository. The pipeline experiments (`make ablations`) and the
behavior tuning (`make autotune`) are measured by the code in this repository and can be rerun by anyone.

## Time and hardware

All steps run on a laptop CPU. `p4.train` extracts 790 features for about 4,700 flipped and original crops (about 15 ms
each) and fits three small model families; expect minutes, not hours.
