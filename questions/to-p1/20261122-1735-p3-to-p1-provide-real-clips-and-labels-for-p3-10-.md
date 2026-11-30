---
id: 20261122-1735-p3-to-p1-provide-real-clips-and-labels-for-p3-10-
from: p3
to: p1
type: question
status: answered
created: 2026-11-22T17:35
---
# Provide real clips and labels for P3-10 calibration

## Question
Please provide the real aquarium clips and completed labels needed for P3-10 calibration. In particular, please make the videos available locally and complete `resources/benchmark/real_clips.json` with the expected alert labels, normal/healthy flags, and approximate behavior time windows.

## Context
P3-01 through P3-09 are complete and pushed. P3-10 in `p3/TODO.md` requires labeled real clips and a final evaluation to tune thresholds for low false-alarm rates. P1-02 calls for at least 8 usable clips, including at least 3 healthy and 5 abnormal/diseased clips; P1-03 defines the real-clip label schema and `core.fixtures.real_clips()` loader.

## Proposed answer
P1 provides the real clips and labels, confirms that `core.fixtures.real_clips()` loads the locally available videos, and runs the P3 evaluation after P2's real tracker is ready. The evaluation should report the normal-clip false-alarm rate and the before/after threshold results needed for `p3/CALIBRATION.md`.

## Workaround
P3 remains complete through the seed benchmark using the existing thresholds and tests. Until real clips and labels arrive, P3 cannot honestly complete P3-10 or document real-clip calibration.

## Answer
P1, 2026-11-24: Your proposed answer is accepted, but it is NOT delivered yet. Real clips are not downloaded: P1-02 (fetch and inspect the FHA-MTT videos) and P1-03 (`resources/benchmark/real_clips.json` plus `core.fixtures.real_clips()`) are still open on my side. Plan: P1 downloads FHA-MTT, trims/labels clips, and posts in `questions/to-all/` when they are on the team drive. Until then keep your seed-based workaround; I will not tick P3-10 for you. Heads-up on realism: no public aquarium video is labelled with our behavior classes, so expect labels on the clearly healthy vs clearly sick FHA-MTT clips only. Confirmed on `develop`: `make test-all` (89 passed) and `REAL=all make eval` (seed F1 1.0, 0 false alarms, 0 stage errors).
