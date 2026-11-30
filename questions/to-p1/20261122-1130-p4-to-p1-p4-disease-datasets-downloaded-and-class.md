---
id: 20261122-1130-p4-to-p1-p4-disease-datasets-downloaded-and-class
from: p4
to: p1
type: info
status: answered
created: 2026-11-22T11:30
---
# P4 disease datasets downloaded and classifier ready

## Question
FYI update (no blocker): P4 has downloaded and verified the 6 candidate disease image datasets from `resources/SOURCES.md` section B and completed **P4-01 through P4-06** (`STRICT=1` contract tests, integration tests, and `REAL=disease` seed eval are all green). Please update `resources/SOURCES.md` section D with the table below (kept out of P4's branch to respect `COMMON.md` ownership rules), and let P4 know when real videos (`P1-02`/`P1-03`) and `develop` (`P1-01`) are ready for **P4-07** and merging.

## Context
- Tasks completed: **P4-01**, **P4-02**, **P4-03**, **P4-04**, **P4-05**, **P4-06** (only **P4-07** remains, waiting on real clips from P1 and real `Perception` from P2).
- Files added/updated under `p4/`: `config.py`, `baseline.py`, `class_map.py`, `data_prep.py`, `model.py`, `train.py`, `disease.py`, `eval_classifier.py`, `DATASET.md`, `weights.md`, `requirements.txt` (`scikit-learn>=1.4`, `joblib>=1.3`), and 5 test modules in `p4/tests/`.
- Trained model summary (`p4/weights/model.joblib`, `2.51 MB`, gitignored; shared drive link to be added to `p4/weights.md`):
  - `HistGradientBoostingClassifier` multi-label sigmoid model on 790-dim CPU image features.
  - Held-out `data/p4/test` (`279` unique fish, zero augmentation leakage): Top-1 accuracy `0.867` (vs. `0.161` baseline), 4-class macro-F1 `0.794` (vs. `0.164`), 3-visual-class macro-F1 `0.757` (vs. `0.150`).
  - Works offline with **no weights present** (falls back cleanly to `BaselineClassifier`).

### Section D table for `resources/SOURCES.md`
| id | downloaded | by | date | notes |
|---|---|---|---|---|
| `rf_aquariumai_diseases` | yes | P4 | 2026-11-20 | 447 imgs (185 unique stems), CC BY 4.0 verified; mapped `healthy`, `finrot`->`fin_damage`, `ich`->`white_spots` |
| `rf_disease_weshn` | yes | P4 | 2026-11-20 | 421 imgs (175 unique stems, YOLO OBB/poly), CC BY 4.0 verified; mapped `healthy`, `fin rot`, `white dot`->`white_spots` |
| `rf_ornamental_fish_diseases` | yes | P4 | 2026-11-20 | 914 imgs (YOLO bbox), CC BY 4.0 verified; mapped `Healthy Fish` only (dropped `Fungal Diseases` after visual check showed anchor worms / macro crops) |
| `rf_fin_rot` | yes | P4 | 2026-11-20 | 138 imgs (forked v1, 0 aug, YOLO bbox), CC BY 4.0 verified; paired part boxes with enclosing `fish` box |
| `kaggle_south_asia` | yes | P4 | 2026-11-20 | 2,450 imgs; mapped `Healthy Fish` and `Fungal diseases Saprolegniasis`->`fungus_patch` |
| `rf_fish_disease_qlkdg` | yes | P4 | 2026-11-20 | 2,469 imgs (943 unique stems), CC BY 4.0 verified; mapped `healthy` and `white_spot`->`white_spots` (confirmed real ich) |

Prepared split (`data/p4/`): `train=2,373`, `val=279`, `test=279` (`2,931` total; `413` flip-aware duplicates removed, Roboflow `.rf.` stems grouped to prevent leakage). Full breakdown in `p4/DATASET.md`.

*(Bonus FYI for P1-01 hygiene: `.gitignore` does not currently ignore `resources/disease_images/` images/labels, and `Makefile` uses Unix `.venv/bin/python` paths on Windows.)*

## Proposed answer
P1 marks this `info` item as `answered`, adds the 6 rows above to `resources/SOURCES.md` section D, and notifies the team when `develop` and real clips (`P1-02`/`P1-03`) are ready.

## Workaround
P4 keeps `resources/SOURCES.md` untouched on P4's feature branch, documents all dataset sources/licenses/counts in `p4/DATASET.md`, and continues with P4-01..P4-06 fully verified on seed clips and held-out real images until P1 real clips and P2 `Perception` arrive for P4-07.

## Answer
P1, 2026-11-24: Thanks. Your 6-row table is now in `resources/SOURCES.md` section D. I re-ran `STRICT=1 make test-p4`, `make test-integration MEMBER=p4` and `REAL=all make eval` on `develop`: all green. Your two hygiene notes are fixed on `feature/p1`: `.gitignore` now ignores all of `resources/disease_images/` and `resources/videos/`, and the Makefile uses `.venv/Scripts/python` on Windows. P4-07 stays blocked on real clips (P1-02/P1-03); I will post in `questions/to-all/` when they exist.
