# P4 Visual Disease Dataset (`p4/DATASET.md`)

Prepared by `python -m p4.data_prep` from raw images under `resources/disease_images/` (gitignored) into `data/p4/{train,val,test}/{healthy,white_spots,fin_damage,fungus_patch}/`.

## 1. Sources, Licenses & Class Mapping

All mappings live in `p4/class_map.py`. Roughly 20 sample images per class (stratified across sources) were visually inspected before finalizing the mapping.

| source id | format | license | raw images | mapped classes | dropped classes & inspection notes |
|---|---|---|---:|---|---|
| `rf_aquariumai_diseases` | Classification folders | **CC BY 4.0** (verified in export README) | 447 (185 unique stems) | `healthy` → `healthy`, `finrot` → `fin_damage`, `ich` → `white_spots` | Dropped `popeye`, `velvet`. Real aquarium bettas; contained Roboflow `.rf.` horizontal flips & rotations (handled via group split + flip-aware dHash). |
| `rf_disease_weshn` | YOLO OBB/polygon (9 tokens/line) | **CC BY 4.0** (verified in export README) | 421 (175 unique stems; 519 boxes) | `healthy` → `healthy`, `fin rot` → `fin_damage`, `white dot` → `white_spots` | Real aquarium fish; confirmed `white dot` is ich. Contained Roboflow `.rf.` cutout/flip augmentations (grouped by base stem). |
| `rf_ornamental_fish_diseases` | YOLO bbox | **CC BY 4.0** (verified in export README) | 914 (1,598 boxes) | `Healthy Fish` → `healthy` | Dropped `Bacterial Diseases`, `Parasitic Diseases`, `White Tail Diseases`, **and `Fungal Diseases`** (visual inspection revealed many `Fungal Diseases` boxes were anchor worms / *Lernaea* or blurry macro skin patches rather than whole-fish cottony fungus). |
| `rf_fin_rot` | YOLO bbox (forked v1, 0 aug) | **CC BY 4.0** (verified in `data.yaml`) | 138 (374 boxes) | `Fin rot` / `Fin Lesions` → `fin_damage`, `White spot` → `white_spots`, `Saprolegniasis` → `fungus_patch` | Dropped `Aeromoniasis`, `Gill disease`, `Rotten Gills`. Part-level disease boxes sitting inside a whole-fish `fish` box were expanded to the enclosing `fish` box to match P2's whole-fish crops. |
| `kaggle_south_asia` | Classification folders | Verify Kaggle page terms before redistribution | 2,450 | `Healthy Fish` → `healthy`, `Fungal diseases Saprolegniasis` → `fungus_patch` | Dropped 3 bacterial classes, `Parasitic diseases`, `Viral diseases White tail disease`. Primary source of clean whole-fish Saprolegnia (`fungus_patch`). |
| `rf_fish_disease_qlkdg` | Classification folders | **CC BY 4.0** (verified in export README) | 2,469 (943 unique stems) | `healthy` → `healthy`, `white_spot` → `white_spots` | Dropped `aeromonas`, `tilv`. Visual inspection confirmed `white_spot` is freshwater fish ich (not shrimp WSSV). Grouped by `.rf.` base stem to prevent leakage. |

Not downloaded / intentionally skipped: `hf_curapeces` (placeholder license — avoided per `resources/SOURCES.md`), `hf_stafdd` and `mendeley_matsyadx` (optional low-priority farmed carp sets; already have >2,100 healthy images).

## 2. Cleaning, Deduplication & Split Policy (`p4/data_prep.py`)

1. **Detection cropping:** Standard 5-token YOLO boxes and 9-token YOLO polygon/OBB annotations are converted to tight bounding boxes (with 5% padding). For datasets containing whole-fish `fish` boxes alongside part boxes (`rf_fin_rot`), each disease box inside a `fish` box uses the enclosing `fish` box.
2. **Quality filters:** Unreadable files (`0` found) and crops with `min(H, W) < 64 px` (`13` dropped) are skipped.
3. **Anti-leakage deduplication:**
   - **Flip-aware perceptual dHash** (64-bit dHash, Hamming distance ≤ 3 against both original and horizontal flip) removed `413` exact and near-duplicate images across datasets.
   - **Base-stem group splitting:** Roboflow pre-augmented copies (`<stem>.rf.<hex>`) are grouped by `(source_id, base_stem)` before the deterministic seeded (`seed=42`) 70/15/15 split, so augmented variants of a fish never straddle train and val/test. Validation and test splits keep at most 1 image per unique source stem so held-out metrics count unique fish honestly.
4. **Resizing:** Every output image is resized keeping aspect ratio so `max(H, W) = 224` and saved as JPEG (`quality=92`).

## 3. Resulting Split Counts

| class | train | val | test | total | sources contributing |
|---|---:|---:|---:|---:|---|
| `healthy` | 1,782 | 193 | 193 | 2,168 | `rf_ornamental_fish_diseases` (844), `rf_fish_disease_qlkdg` (838), `kaggle_south_asia` (206), `rf_aquariumai_diseases` (145), `rf_disease_weshn` (135) |
| `white_spots` | 136 | 13 | 14 | 163 | `rf_disease_weshn` (120), `rf_aquariumai_diseases` (27), `rf_fish_disease_qlkdg` (16) |
| `fin_damage` | 287 | 38 | 37 | 362 | `rf_fin_rot` (134), `rf_disease_weshn` (128), `rf_aquariumai_diseases` (100) |
| `fungus_patch` | 168 | 35 | 35 | 238 | `kaggle_south_asia` (238) |
| **TOTAL** | **2,373** | **279** | **279** | **2,931** | Skipped: `unreadable=0`, `too_small=13`, `unmapped=3,874`, `duplicates=413` |

## 4. Known Data Gaps & Bias Notes (Honest Limitations)

- **Class imbalance:** `healthy` makes up ~74% of all samples, while `white_spots` has only `136` train / `14` unique test fish. Training must use class-balanced loss weighting (`pos_weight` / `class_weight="balanced"`).
- **Single-source `fungus_patch`:** After dropping noisy `rf_ornamental_fish_diseases` fungal crops, `fungus_patch` comes almost entirely from `kaggle_south_asia`. A model could overfit to `kaggle_south_asia`'s background/lighting (white/studio or out-of-water backgrounds) rather than cottony fungus texture alone.
- **Aquarium vs. farm domain gap:** `kaggle_south_asia`, `rf_fish_disease_qlkdg`, and part of `rf_fin_rot` include out-of-water / aquaculture photos rather than in-tank swimming fish; expect reduced generalization on real aquarium video crops (evaluated in P4-07).
- **Single-label ground truth:** Public source datasets assign one disease folder/box per fish, whereas `ModelClassifier` outputs independent sigmoid probabilities so multi-sign fish can still fire multiple labels at inference time.

## 5. Model Choice & Rationale (P4-04)

Because the deduplicated, leak-free training split has `2,373` images (`136–287` per disease class, augmented to `4,746` with horizontal flips) and the project targets laptop CPU execution across Python 3.11–3.14 without GPU requirements, we chose a **scikit-learn multi-label tabular-on-image-features model** (`p4/model.py`, `p4/train.py`) instead of a heavy PyTorch CNN:

- **Features (790-dim float32, CPU ~15 ms/crop):** aspect/size scalars, global & center-vs-border HSV + CIE-LAB color histograms/statistics, multi-scale morphological white top-hat & bright low-sat opening cues, Sobel/Laplacian/Canny edge + 16-bin LBP texture histograms, an OpenCV 4/5-portable 64×64 Dalal–Triggs HOG descriptor, and the 3 `BaselineClassifier` domain scores.
- **Multi-label sigmoid architecture:** One independent class-balanced binary classifier per label in `VISUAL_LABELS` (`white_spots`, `fin_damage`, `fungus_patch`), with per-label logit-bias calibration tuned on `val` so `0.5` is the operating threshold and a fish can fire multiple labels independently.
- **Validation model selection (`val`, 279 unique fish):**
  - `logreg` (`StandardScaler + LogisticRegression`): `val_macro_f1_visual = 0.551`, `val_top1 = 0.717`
  - `rbf_svc` (`StandardScaler + RBF SVC`): `val_macro_f1_visual = 0.655`, `val_top1 = 0.828`
  - **`hgb` (`HistGradientBoostingClassifier`, selected):** `val_macro_f1_visual = 0.770`, `val_macro_f1_4class = 0.809`, `val_top1 = 0.885`
- **Held-out test results (`data/p4/test`, 279 unique fish, `p4/weights/model.joblib` = 2.51 MB):**
  - Top-1 accuracy: **0.867** (vs. `0.161` baseline)
  - Macro F1 (4-class): **0.794** (vs. `0.164` baseline)
  - Macro F1 (3 visual classes): **0.757** (vs. `0.150` baseline)
  - Per-class F1: `healthy = 0.906`, `white_spots = 0.643`, `fin_damage = 0.683`, `fungus_patch = 0.944`
  - *Honest caveat:* `fungus_patch` F1 (`0.944`) is likely optimistic because all `fungus_patch` samples come from a single source (`kaggle_south_asia`), whereas `white_spots` (`0.643`, `n=14` test) and `fin_damage` (`0.683`, `n=37` test) span 3 different Roboflow datasets.


