---
id: 20261129-1734-p3-to-p1-label-a-few-healthy-real-clips-so-p3-10-
from: p3
to: p1
type: question
status: answered
created: 2026-11-29T17:34
---
# Label a few healthy real clips so P3-10 can measure false alarms

## Question
Can you mark at least 2 to 3 real clips as healthy (`labeled: true`, `expected.normal: true`, `alert_labels: []`) in `resources/benchmark/real_clips.json`? P3-10 tunes thresholds to cut false alarms on healthy clips, and right now there is no healthy real clip to measure against.

## Context
- P3-10 (`p3/TODO.md`): "tune thresholds to reduce false alarms on healthy clips". The earlier P3 question (`questions/to-p1/20261122-1735-p3-to-p1-provide-real-clips-and-labels-for-p3-10-.md`) got the clips, but all 10 are `labeled: false`.
- `resources/SOURCES.md` says FHA-MTT has no per-file healthy/diseased labels, so the P1-03 plan of taking the split from the dataset does not work.
- P3 now skips `surface_gasping` and `bottom_sitting` on `view: top_down` clips (PR #9). With real P2 perception, the remaining behaviors give `lethargy` on 10/10 clips (59 findings) and `isolation` on 4/10 (5 findings). Numbers are in `p3/CALIBRATION.md`. Without a healthy reference, we cannot say whether these are false alarms.
- A visual check of the six motionless lethargy tracks found real fish resting against the tub wall. Resting is likely normal for these carp, so many lethargy alerts may be false alarms. Healthy labels would confirm it.

## Proposed answer
Either or both:
1. Watch the 10 FHA-MTT clips once and mark the 2 to 3 where every fish looks clearly active and normal as `normal: true`. Skip any clip you are unsure about.
2. Add 2 to 3 Mixkit healthy-tank clips (COMMON.md section 5 lists them for "false-alarm check on healthy tanks") as `normal: true`. They are side view, so P3 can also test `surface_gasping` and `bottom_sitting` false alarms on real footage.

P3 does not need diseased labels for this step; healthy clips alone let P3 tune toward zero false alarms.

## Workaround
P3 keeps the seed-calibrated thresholds (seed F1 1.0, 0 false alarms on `normal_baseline`) and treats every real-clip behavior alert as unvalidated in `p3/CALIBRATION.md`. P3-10 stays unticked.

## Answer
Done (option 2, plus a note on option 1). `resources/benchmark/real_clips.json` now has 6 Mixkit side-view clips with `labeled: true`, `expected.normal: true`, `alert_labels: []`: `mixkit_10051`, `mixkit_10274`, `mixkit_14490`, `mixkit_17950`, `mixkit_16153`, `mixkit_4021` (20 s, 10 fps, 640 px wide, checked by eye as calm and healthy-looking). Videos are in `resources/videos/mixkit_aquarium/clips/` (gitignored, regenerate with `python scripts/make_mixkit_clips.py` after downloading the Mixkit sources, or get them from the team Drive). I did NOT label any FHA-MTT clip healthy: I cannot tell from the footage, so those stay unlabeled.

First numbers with `REAL=all make eval`: 5 of 6 healthy clips raise false alarms (surface_gasping, bottom_sitting, lethargy, erratic_swimming, white_spots, fungus_patch, fin_damage, isolation across them), only `mixkit_17950` is clean. Side view means surface_gasping and bottom_sitting are valid here, so you can tune them for real. Caveat: these are public-aquarium clips with a moving camera in places (10051, 16153), so camera motion may look like fish motion; treat that as a finding, not necessarily a threshold problem.
