# Model metrics, figures and dashboards

This folder holds everything about how well the model does. Two kinds of numbers appear, and every figure says which:

- **Recorded** (`recorded_metrics.json`): disease-classifier results produced by P4 on the machine that has the datasets, copied from the
  project report. Not recomputed here.
- **Measured** (`data/ablations.json`, `data/p3/autotune.json`): produced by code in this repository. Rerun with `make ablations`
  and `make autotune`.

## Figures

| File | What it shows | Source |
|---|---|---|
| [`01_per_class_prf.png`](figures/01_per_class_prf.png) | Per-class precision, recall and F1 of the HistGradientBoosting classifier on the 279 held-out fish, next to the untrained classical baseline. | recorded by P4 (docs/metrics/recorded_metrics.json) |
| [`02_model_selection.png`](figures/02_model_selection.png) | Left: three model families compared on the validation split. Right: 5-fold stratified cross-validation without augmentation, which shows the variance and the minority-class weakness when training data is scarce. | recorded by P4 (docs/metrics/recorded_metrics.json) |
| [`03_permutation_importance.png`](figures/03_permutation_importance.png) | How much each hand-built feature group matters per label. The large 'Aspect and size' value for fungus_patch exposed a dataset shortcut (framing) rather than disease evidence. | recorded by P4 (docs/metrics/recorded_metrics.json) |
| [`04_dataset_splits.png`](figures/04_dataset_splits.png) | Leak-free 70/15/15 split by source group (2,373 / 279 / 279) and the class imbalance that motivates class-balanced training and logit-bias calibration. | recorded by P4 (docs/metrics/recorded_metrics.json) |
| [`05_false_alarm_reduction.png`](figures/05_false_alarm_reduction.png) | Alerts raised on footage that should be clean, before and after the P3 and P4 real-clip guards. | recorded by P4 (docs/metrics/recorded_metrics.json) |
| [`06_stage_ablation.png`](figures/06_stage_ablation.png) | Ablation over which pipeline stages are real. Making P3 real costs one seed label (erratic swimming) and adds false alarms on real clips; P4 adds none after the guards. | measured in this repo (scripts/run_ablations.py) |
| [`07_duration_tradeoff.png`](figures/07_duration_tradeoff.png) | A longer minimum track length removes false alarms from tracker fragments on real clips but eventually drops genuine short tracks. | measured in this repo (scripts/run_ablations.py) |
| [`08_confidence_threshold.png`](figures/08_confidence_threshold.png) | Raising the reporting threshold trades recall on seed clips for fewer false alarms. | measured in this repo (scripts/run_ablations.py) |
| [`09_p4_guards.png`](figures/09_p4_guards.png) | Visual alerts raised on the 16 real clips (none known to show disease) under different P4 guard settings. | measured in this repo (scripts/run_ablations.py) |
| [`10_view_awareness.png`](figures/10_view_awareness.png) | Surface-gasping and bottom-sitting need a side view; from a top-down camera they are meaningless, so P3 disables them for top-down clips. Without that, 15 impossible depth alerts appear. | measured in this repo (scripts/run_ablations.py) |
| [`11_p3_autotune.png`](figures/11_p3_autotune.png) | P3 rule tuning: permutation importance of motion features, 5-fold grouped cross-validation of shipped vs tuned thresholds, and parallel search speed-up. | measured in this repo (make autotune) |

Not drawn yet because they need the test-set predictions from a retrain: `12_confusion_matrix.png` and `13_roc_pr_calibration.png`
(confusion matrix, ROC, precision-recall and calibration curves). Run `make retrain` on a machine with the datasets (see
[`../RETRAIN.md`](../RETRAIN.md)), then `make metrics`.

## Core metrics and how to read them

| Metric | Meaning | Why it is here |
|---|---|---|
| Precision | of the alerts raised, the share that were right | false alarms make owners stop trusting the tool |
| Recall | of the real problems, the share caught | a missed sick fish is the costly error |
| F1, macro-F1 | balance of the two; macro averages classes equally | 74% of images are healthy, so plain accuracy flatters |
| Top-1 accuracy | share of fish whose best class is right | reported, but not trusted alone |
| False alarms per minute | alerts per minute of healthy video | the key metric on real footage |
| Real-time factor | video seconds per compute second | CPU budget |
| Permutation importance | F1 lost when a feature group is shuffled | shows what the model relies on, and exposed a shortcut |

## Dashboards (TensorBoard)

```bash
make tensorboard          # writes runs/aquawatch and opens TensorBoard on http://localhost:6006
```

Tabs: **Scalars** (per-class metrics, the track-length and confidence sweeps), **Images** (all figures), **Text** (provenance and this
guide), **HParams** (every ablation run with its outcome). After `make retrain` it also logs the new training metrics.

## Regenerate everything

```bash
make autotune      # behavior thresholds: 5-fold CV, random search, permutation importance, HPC timing  (6 s)
make ablations     # stage / threshold / guard ablations on 10 seed + 16 real clips                   (about 25 min)
make metrics       # redraw the figures
make tensorboard   # logs + dashboard
```
