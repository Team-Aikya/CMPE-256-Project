# P4 TODO: Visual disease classifier

## Role
**P4 looks at the fish itself.** One sentence goal: given frames and fish tracks, detect visible signs of `white_spots`, `fin_damage` and `fungus_patch` on individual fish and report them as findings with a confidence and a snapshot, never raising.

## Inputs
- `core.schemas.Clip` frames through `clip.iter_frames(stride)`, and `core.schemas.TrackSet` (from P2, or ground truth from the mock on seed clips).
- `core.video.crop_box(frame, box, pad=0.1)` for crops; `core.video.save_image` for snapshots.
- Training/eval images in `resources/disease_images/<id>/` (heavy, gitignored). **Candidates are already researched in `resources/SOURCES.md` section B** (Roboflow and Kaggle sets with licenses and class maps). **P4 downloads them** (steps in SOURCES.md section C: free Roboflow account, Kaggle token) and records what was downloaded in SOURCES.md section D (you may edit that one table in `resources/SOURCES.md`; tell P1 via `questions/to-p1/` type `info`).
- Seed clips with visual labels: `ich_white_spots`, `fin_damage`, `fungus_patch`, `mixed_sick_fish` (synthetic cartoons; good for plumbing and a baseline only).

## Outputs
- `p4/disease.py`: `class DiseaseClassifier(core.interfaces.DiseaseClassifier)`, `run(self, clip, tracks) -> list[Finding]`. Only `kind="visual"`, labels in `core.labels.VISUAL_LABELS`, `track_id` from the given tracks, `source="p4.disease"`.
- Per finding: `confidence` in 0..1, `t_start/t_end` = first/last sampled time where the sign was seen, `snapshot_path` = `data/snapshots/<clip_id>_t<track_id>_<label>.jpg` (the best crop), `evidence = {"n_crops": int, "frac_positive": float, "mean_prob": float, "backend": "baseline|model"}`.
- `p4/config.py`: all thresholds in one place. Weights in `p4/weights/` (gitignored). Dataset output only under `data/p4/`.

## Tasks (in dependency order)
- [x] **P4-01** Skeleton class (merge early)
  - Files: `p4/disease.py`, `p4/config.py`, `p4/tests/test_skeleton.py`.
  - Behavior: `run` returns `[]`. `config.py` has `MAX_CROPS_PER_TRACK=10`, `MIN_FRAC_POSITIVE=0.4`, `MIN_CROP_PX=16`, `FINDING_MIN_CONF=0.5`.
  - Acceptance: `make test-p4` passes without skips; `make test-integration MEMBER=p4` green.
- [x] **P4-02** Dataset collection and preparation
  - Files: `p4/data_prep.py`, `p4/DATASET.md`.
  - Behavior: first download the sets listed in SOURCES.md section B (start with `rf_aquariumai_diseases`, `rf_disease_weshn`, `rf_ornamental_fish_diseases`, `rf_fin_rot`; add `kaggle_south_asia` for `fungus_patch`), confirm each page's license and class list, and view ~20 sample images per class to confirm the mapping. Put the mapping in `p4/class_map.py` (source folder name -> our class, or `None` to drop). For detection-format sets, crop the labelled boxes into classifier images. Drop images that are mislabeled, tiny (< 64 px) or exact/near duplicates across sets (hash-based dedupe, so the same picture never lands in both train and test). Then `python -m p4.data_prep` reads `resources/disease_images/**` and writes `data/p4/{train,val,test}/<class>/*.jpg` with classes `healthy, white_spots, fin_damage, fungus_patch` (deterministic seeded split 70/15/15, resized so the long side is 224). Handles unreadable images (skip and count). Prints class counts. `DATASET.md` lists each source, license, how classes were mapped (e.g. ich -> white_spots, fin rot -> fin_damage, saprolegnia/fungal -> fungus_patch).
  - Acceptance: re-running gives identical splits; a summary table of class counts is printed; if `resources/disease_images/` is missing, print a clear message and exit 0.
- [x] **P4-03** Baseline classifier (no training, works offline)
  - Files: `p4/baseline.py`, test `p4/tests/test_baseline.py`.
  - Behavior: `class BaselineClassifier` with `predict(crop) -> dict[label, prob]` using simple image features: white/bright speckle density on the body mask for `white_spots`, large low-saturation bright blob ratio for `fungus_patch`, tail-region mass vs body mass for `fin_damage`. Return a probability per VISUAL label (no "healthy" key; healthy = all low). Must work on a 1-pixel or all-black crop (returns zeros).
  - Acceptance: on crops cut from the seed clips with GT boxes, each visual seed label scores its own label higher than 0.5 on the affected fish and below 0.3 on healthy fish, at least 80% of crops.
- [x] **P4-04** Trained classifier
  - Files: `p4/model.py`, `p4/train.py`, `p4/weights.md`, tests with a tiny synthetic dataset in `p4/tests/test_model.py`.
  - Behavior: small model on `data/p4` (choose by data size and record the reason in `p4/DATASET.md`: scikit-learn on colour/HOG features if few images, a small pretrained CNN such as MobileNet/ResNet18 fine-tune if enough). `python -m p4.train` saves weights to `p4/weights/model.*` and a metrics file `data/p4/train_metrics.json`. `ModelClassifier.predict(crop) -> dict[label, prob]` with the same signature as the baseline. Loads lazily; if weights are missing it must raise a specific `FileNotFoundError` that `DiseaseClassifier` catches to fall back to the baseline. Multi-label output via sigmoid (a fish can have two signs).
  - Acceptance: test-split macro-F1 recorded in `data/p4/train_metrics.json`; `p4/weights.md` explains where teammates get the weights (shared drive link) and how to place them.
- [x] **P4-05** `DiseaseClassifier.run`
  - Files: `p4/disease.py`.
  - Behavior: for each track, sample up to `MAX_CROPS_PER_TRACK` frames evenly across the track (iterate `clip.iter_frames(stride)` once, keep only needed indices), crop with `core.video.crop_box`, skip crops smaller than `MIN_CROP_PX`, classify with the model (if weights exist) else the baseline. Aggregate per track and label: `frac_positive` = share of crops with prob >= 0.5; emit a finding if `frac_positive >= MIN_FRAC_POSITIVE` and `confidence = mean prob of positive crops >= FINDING_MIN_CONF`. Save the best crop as the snapshot. Process frames once for all tracks (do not re-read the video per track). Cap total runtime: skip detail if the clip has more than 20 tracks (take the 20 longest). Wrap everything: errors return `[]`.
  - Acceptance: `STRICT=1 make test-p4` green; on seed clips (real class + ground-truth tracks), label sets equal expected visual labels and `normal_baseline` yields none (put this in `p4/tests/test_seed_disease.py`).
- [x] **P4-06** Evaluation on held-out real images
  - Files: `p4/eval_classifier.py`.
  - Behavior: `python -m p4.eval_classifier` writes `data/p4/classifier.md` with per-class precision/recall, a confusion matrix, and the baseline vs model comparison on `data/p4/test`.
  - Acceptance: report exists; states the numbers honestly, including if the model is weak.
- [x] **P4-07** Real-clip check
  - Files: notes in `p4/LIMITS.md`.
  - Behavior: run `REAL=perception,disease make eval` on the real clips (when P1 and P2 have them) and look at the snapshots in `data/snapshots/`. Tune `p4/config.py` for few false alarms. Write the limitations: lighting, resolution, fish too small, fish turned sideways/away, water colour.
  - Acceptance: `p4/LIMITS.md` with at least 5 concrete observed failure cases (clip id + timestamp + what happened).

## DO NOT build
- Fish detection, background subtraction, tracking: **P2**.
- Speed, zones, behavior, isolation: **P3**.
- Alert severity, alert confidence, ranking, alert messages, combining behavior with visual: **P3** (you only emit `Finding`s).
- Annotated video, CLI, UI, scorecard, eval scripts under `scripts/`: **P1**.
- Any LLM or vision-LLM call (the project has no LLM).
- Any change to `core/` or `tests/`.

## Handoff checklist (all must pass before merging to `develop`)
- [x] `STRICT=1 make test-p4` green
- [x] `make test-integration MEMBER=p4` green
- [x] `REAL=disease make eval` runs with 0 stage errors; `normal_baseline` has no false alert
- [x] works with NO weights present (baseline fallback) so teammates and CI never need the weights
- [x] all P4-xx boxes above ticked
- [x] `p4/requirements.txt` accurate; `make setup` works from a clean clone
- [x] no weights, images or datasets committed
- [x] no files changed outside `p4/`
- [x] open questions addressed to P4 answered

## Cross-references
- **P2 (`p2/TODO.md`)** provides `TrackSet` with boxes covering the whole fish body; you crop with pad 0.1. If boxes cut off fins or tails, send P2 a question with the clip id.
- **P3 (`p3/TODO.md`)** consumes your `Finding`s inside `AlertFusion` (it merges them with behavior findings, sets severity and message). Keep `label`, `track_id`, `confidence`, time window and `snapshot_path` accurate because it relies on them.
- **P1 (`p1/TODO.md`)** shows your `snapshot_path` images in the UI, provides `resources/disease_images/` intake (P1-02) and the seed visual clips.
