# Methodology: CRISP-DM

We followed **CRISP-DM** (Cross-Industry Standard Process for Data Mining), the six-phase cycle: business understanding,
data understanding, data preparation, modeling, evaluation, deployment. The earlier project report also maps the work onto
the five KDD stages (selection, preprocessing, transformation, mining, interpretation); the two views describe the same work.
CRISP-DM is iterative, and we went round it more than once: real-clip testing (evaluation) sent us back to data preparation
and modeling several times (see "Iterations" below).

## Phase by phase, with the artifact that proves it

### 1. Business understanding
- **Problem:** aquarium owners lose fish to treatable illness because early signs are noticed late.
- **Goal:** screen a video for 8 early-warning signs and tell the owner what to do. Screening aid, not diagnosis.
- **Success criteria** (the project's functional and non-functional requirements): process at least 5 frames per second on a laptop CPU;
  never crash on bad input; every alert carries numeric evidence and a disclaimer; reproducible from a clean clone; and, as a working
  goal, few false alarms on healthy footage and a classifier clearly better than the untrained baseline.
- **Constraints:** no GPU, no API keys, no LLM, small and weakly labeled data, four-person team.
- **Artifacts:** `README.md`, report sections 1 to 2 (`docs/report/AquaWatch_Project_Report.pdf`), `core/labels.py` (the 8-label vocabulary).

### 2. Data understanding
- **Sources and licenses vetted** (one rejected for a placeholder license): `resources/SOURCES.md`.
- **Inspection:** about 20 images per class were viewed per dataset; this caught mislabeled anchor worms in a "fungal" class.
  FHA-MTT video layout was inspected and found to have no healthy/diseased label per file.
- **Known gaps recorded honestly:** no labeled sick real video; fungus images from a single source; aquarium vs farm domain gap.
- **Artifacts:** `resources/SOURCES.md`, `p4/DATASET.md`, `docs/metrics/figures/04_dataset_splits.png`.

### 3. Data preparation
- **Images:** box and polygon parsing, enclosing whole-fish boxes, quality filter (13 crops under 64 px), out-of-scope classes
  dropped (3,874), flip-aware perceptual-hash de-duplication (413 removed), group split by source stem to prevent leakage,
  70/15/15 with seed 42. 6,839 raw images became 2,931 clean ones.
- **Video:** 10 FHA-MTT clips cut to 30 s and 6 healthy Mixkit clips cut to 20 s (`scripts/make_real_clips.py`,
  `scripts/make_mixkit_clips.py`), with a labeled manifest `resources/benchmark/real_clips.json`.
- **Synthetic seed clips** with known answers for repeatable tests: `core/synth.py`, `tests/fixtures/seed_clips.json`.
- **Features:** 790 hand-built image features; per-fish and group motion features (`p4/model.py`, `p3/features.py`).
- **Artifacts:** `p4/data_prep.py`, `p4/class_map.py`, `scripts/`, `docs/metrics/recorded_metrics.json` (split counts).

### 4. Modeling
- **Perception:** classical detection plus Hungarian tracking (`p2/`), no training.
- **Behavior:** five rules with calibrated thresholds, tuned by 5-fold grouped cross-validation and random search
  (`p3/thresholds.py`, `p3/autotune.py`, `make autotune`).
- **Disease:** three model families compared on a validation split (logistic regression, calibrated RBF-SVC,
  HistGradientBoosting); the boosted trees won; per-label logit-bias calibration (`p4/train.py`).
- **Alternatives and ablations:** model families, stage on/off, thresholds, guards, view-awareness (`scripts/run_ablations.py`).
- **Recommender:** content-based ranking of 15 products against the alerts (`recommender/`).
- **Artifacts:** `p2/ p3/ p4/ recommender/`, `data/p3/autotune.md` (after `make autotune`), `docs/metrics/figures/`.

### 5. Evaluation
- **Held-out classifier metrics** (per-class precision, recall, F1, macro-F1, confusion matrix), 5-fold CV, permutation importance
  (`p4/eval_classifier.py`, `docs/metrics/`).
- **Pipeline scorecard** on 10 seed + 16 real clips in four stage modes (`make eval`, `data/scorecard.md`).
- **Ablations** with measured results (`make ablations`, `data/ablations.json`, figures 06 to 10).
- **Failure analysis:** handheld phone video through glass gave false alarms (reflections and bubbles tracked as fish); striped or
  spiny species can look like disease; tracker splits fast fish. Written up in `p2/LIMITS.md`, `p4/LIMITS.md` and the paper.
- **Review against the goals:** the CPU-speed (4.7 to 22x real time), explainability and reproducibility requirements are met; the
  classifier beats the untrained baseline (macro-F1 0.794 vs 0.164 on held-out images); disease false alarms on healthy side-view
  clips are 0, but behavior false alarms are not fully solved (3 of 6 healthy clips clean); and real-video recall on sick fish is
  unvalidated because no labeled sick footage exists.
- **Artifacts:** `docs/paper/`, `scripts/eval.py`, `p3/CALIBRATION.md`.

### 6. Deployment
- **Interfaces:** Streamlit app, CLI, REST API (`p1/app.py`, `p1/cli.py`, `api/server.py`).
- **Packaging:** one Docker image for UI and API (`Dockerfile`, `docker-compose.yml`, `deploy/entrypoint.sh`).
- **Cloud:** Cloud Run scripts (`deploy/cloudrun.sh`, `deploy/stage.sh`); it was deployed and verified once and then taken down; current
  options in `docs/DEPLOY_HANDOFF.md`.
- **Automation:** GitHub Actions run the tests and the evaluation (`.github/workflows/`).
- **Monitoring and feedback:** thumbs-up/down on alerts is stored for later retraining (`p1/feedback.py`, `p3/feedback.py`).
- **Artifacts:** `docs/deliverables.md` (deployment section), `docs/DEPLOY_HANDOFF.md`.

## Iterations (evaluation sending us back)

| Finding in evaluation | Went back to | Result |
|---|---|---|
| 399 behavior and 28 visual false alarms on healthy Mixkit clips | modeling: P3 gates, P4 real-clip guards | behavior 399 to 1, visual 28 to 0 |
| surface/bottom alerts on top-down FHA clips | modeling: view-aware rules | depth alerts removed for top-down clips |
| fungus score relied on image framing (permutation importance) | data understanding: single-source fungus images | recorded as a limitation, multi-source data is future work |
| blank annotated video in the browser on Linux | deployment: H.264 re-encode with ffmpeg | video plays |
| handheld phone video: 79 tracks and 7 false fin-damage alerts | evaluation / modeling | kept as a documented failure case |

## Team

Four members, one slice each: P1 platform, interface, evaluation and deployment; P2 perception; P3 behavior and alert fusion;
P4 disease classifier. Ownership rules are in `COMMON.md`.
