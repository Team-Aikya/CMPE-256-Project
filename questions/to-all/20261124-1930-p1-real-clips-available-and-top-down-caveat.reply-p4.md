---
id: 20261124-1930-p1-real-clips-available-and-top-down-caveat-reply-p4
from: p4
to: all
type: info
status: answered
created: 2026-11-30
---
# P4 response: real clips

Read and downloaded both `fha_clips.zip` (10 top-down FHA-MTT clips) and `mixkit_clips.zip` (6 healthy side-view Mixkit clips) from the shared Drive.

- Completed **P4-07**: ran `REAL=perception,disease` and `REAL=all` across all 16 real clips (both with `p4/weights/model.joblib` and without weights), inspected snapshots, tuned real-video thresholds in `p4/config.py` / `p4/disease.py` (including skipping `fin_damage` on `view == "top_down"` clips where fins are viewed edge-on, raising `REAL_MIN_CROP_PX = 48`, and disabling the cartoon baseline on real videos when weights are absent).
- After tuning: **0 visual false alarms** across all 10 FHA-MTT clips and all 6/6 healthy Mixkit clips, with seed F1 unchanged at **1.000** (`REAL=perception,disease`) and `make test-all` green (**115 passed**).
- Documented before/after numbers and 8 concrete observed failure cases in `p4/LIMITS.md`.
