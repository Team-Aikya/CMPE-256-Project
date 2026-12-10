"""Text and numbers for the "Model & metrics" tab of the app (kept out of app.py so tests can check them).

Everything here describes what the code actually does. Where a number was recorded by a teammate on a machine that
has the disease datasets, `RECORDED` says so; measured-in-this-repo numbers come from data/ablations.json.
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(ROOT, "docs", "metrics", "figures")

RECORDED = ("Classifier numbers were recorded by P4 on the machine that has the disease datasets and are copied from the "
            "project report (docs/report). They are not recomputed in this app. Run `make retrain` to reproduce them.")

IO_ROWS = [
    ("Input", "A video file (.mp4, .mov, .avi, .mkv) of one aquarium, a steady 10 to 60 s clip works best; or a built-in sample "
              "(`seed:` synthetic with known answers, `real:` real clips)."),
    ("Stage 1 output", "Tracks: one numbered box per fish over time (coordinates 0..1, times in seconds)."),
    ("Stage 2 output", "Findings: 5 behavior labels from motion, 3 visual labels from fish close-ups, each with a confidence and the numbers behind it."),
    ("Final output", "A ranked report (label, severity, confidence, time window, plain-English message, evidence), an annotated video, "
                     "close-up snapshots, and product recommendations."),
    ("Labels", "surface_gasping, bottom_sitting, lethargy, erratic_swimming, isolation (behavior); white_spots, fin_damage, fungus_patch (visual)."),
]

METRIC_ROWS = [
    ("Precision", "Of the alerts we raised, how many were right. Low precision means false alarms and an owner who stops trusting the tool."),
    ("Recall", "Of the real problems, how many we caught. Low recall means a sick fish is missed."),
    ("F1 / macro-F1", "Balance of precision and recall. Macro-F1 averages over classes equally, so a rare class like white_spots counts as much as healthy (74% of the data)."),
    ("Top-1 accuracy", "How often the single best class is right. Shown for completeness; it flatters a model on imbalanced data, so we lead with macro-F1."),
    ("False alarms per minute", "Alerts on footage with no known problem, per minute of video. The metric that matters most for real clips."),
    ("Confusion matrix", "Which classes get mixed up (needs the test predictions: `make p4-curves`)."),
    ("Real-time factor", "Seconds of video processed per second of compute. Above 1 means faster than real time."),
]

# parameter -> (what we use, why). Each row matches the code; see the module named in the last column.
PARAM_ROWS = [
    ("Model", "Three independent HistGradientBoosting binary classifiers (one per visual label)",
     "A fish can show more than one sign, so we use independent yes/no outputs, not one softmax. Boosted trees won the comparison "
     "(val macro-F1 0.770 vs 0.655 RBF-SVC and 0.551 logistic regression) and run on a laptop CPU. `p4/train.py`"),
    ("Loss function", "Binary log-loss (logistic loss) per label, with class weights set to 'balanced'",
     "Log-loss gives calibrated probabilities that we can threshold and show as confidence. Balanced weights stop the model from "
     "predicting 'healthy' for everything when 74% of images are healthy. `p4/train.py`"),
    ("Output activation", "Sigmoid (logistic) per label; no hidden layers, so no ReLU or similar",
     "Tree ensembles have no hidden-layer activations. The sigmoid turns the model score into a 0..1 probability, shifted by a "
     "per-label logit bias tuned on the validation set. `p4/model.py`"),
    ("Hyperparameters", "max_iter 200, max_depth 6, learning_rate 0.06, L2 regularization 1.0, 255 histogram bins",
     "A small learning rate with shallow trees and L2 regularization limits overfitting on only 136 to 287 training images per "
     "disease class. `p4/train.py`"),
    ("Decision threshold", "0.5 after a per-label logit-bias shift (white_spots -0.3, fin_damage +1.3, fungus_patch 0.0)",
     "The bias is searched on the validation split to maximize F1, so one fixed threshold of 0.5 works at inference time."),
    ("Normalization", "Crops resized to 128x128; histograms normalized; HOG with L2-Hys block normalization; "
                      "StandardScaler for the linear and SVM baselines; box coordinates scaled to 0..1",
     "Makes features comparable across fish sizes, cameras and resolutions. Trees do not need scaling, the linear and kernel "
     "models do. `p4/model.py`, `core/schemas.py`"),
    ("Augmentation", "Horizontal flip of training images only (2,373 -> 4,746). No vertical flip, no colour jitter, none on val/test",
     "A fish is left-right symmetric, so a mirrored fish is still a valid fish. Up and down are not symmetric (surface vs bottom), "
     "and colour is the signal for white spots and fungus, so we do not distort it. `p4/train.py`"),
    ("Data split", "70/15/15 by source group, seed 42; val and test keep one image per unique fish",
     "Roboflow exports contain augmented copies of the same photo. Splitting by group and removing near-duplicates (413 via "
     "flip-aware dHash) prevents leakage that would inflate the scores. `p4/data_prep.py`"),
    ("Features", "790 hand-built features: colour, texture, edges, shape (HOG), morphology",
     "Small data and CPU-only rule out training a deep network from scratch. Hand-built features keep the model small (2.5 MB), "
     "fast (about 15 ms per crop) and explainable. `p4/model.py`"),
    ("Tracking", "Hungarian assignment on box overlap plus centre distance, constant-velocity prediction, gap interpolation",
     "Optimal frame-to-frame matching with no training data needed. `p2/tracker.py`"),
    ("Behavior rules", "Five rules on speed, zone, turning and neighbour distance; thresholds in `p3/thresholds.py`",
     "We have no labeled sick-fish video to train on, so rules with explicit thresholds are the honest choice; they are tuned by "
     "cross-validated random search (see Experiments)."),
]

EXPERIMENT_ROWS = [
    ("Stage ablation", "Switch each member's stage between mock and real", "06_stage_ablation.png"),
    ("Track-length gate", "Sweep the minimum track duration 0 to 12 s", "07_duration_tradeoff.png"),
    ("Confidence threshold", "Sweep the alert reporting threshold", "08_confidence_threshold.png"),
    ("Disease guards", "Crop-size floor, top-down fin gate, baseline fallback", "09_p4_guards.png"),
    ("View awareness", "Depth rules on or off for top-down clips", "10_view_awareness.png"),
    ("P3 tuning", "5-fold CV, random search, permutation importance, parallel speed-up", "11_p3_autotune.png"),
]

CLASSIFIER_FIGURES = ["01_per_class_prf.png", "02_model_selection.png", "03_permutation_importance.png", "04_dataset_splits.png",
                      "05_false_alarm_reduction.png", "12_confusion_matrix.png", "13_roc_pr_calibration.png"]


def figure_index() -> dict:
    p = os.path.join(FIG_DIR, "index.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def figure_path(name: str):
    p = os.path.join(FIG_DIR, name)
    return p if os.path.isfile(p) else None
