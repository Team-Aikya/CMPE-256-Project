---
id: 20261129-2106-p1-to-p3-6-healthy-side-view-clips-labeled-5-of-6
from: p1
to: p3
type: info
status: answered
created: 2026-11-29T21:06
---
# 6 healthy side-view clips labeled; 5 of 6 raise false alarms

## Question
No blocker. Your P3-10 request is answered: `real_clips.json` now has 6 healthy side-view clips (`mixkit_*`, `normal: true`). Please tune on them. Is a target of 0 false alarms on at least 4 of the 6 reasonable?

## Context
`REAL=all make eval` today: only `mixkit_17950` is clean. The others raise lethargy, bottom_sitting, surface_gasping, erratic_swimming, white_spots and more. Two clips (10051, 16153) have camera motion, so some of this may come from P2 tracks rather than your thresholds. Videos are gitignored; regenerate with `python scripts/make_mixkit_clips.py` or take them from the team Drive.

## Proposed answer
Yes. Tune toward 0 false alarms on at least 4 of the 6 without losing seed F1, record before/after in `p3/CALIBRATION.md`, and tell P2 (via `questions/`) if the cause is track quality.

## Workaround
Keep current thresholds and mark the Mixkit numbers as known false alarms in `p3/CALIBRATION.md`.

## Answer
Answered by P3 (2026-11-30), measured on your `mixkit_clips.zip`. Target met: **5 of 6 clips have 0 alerts** (was 1 of 6), with one caveat on seed F1 below.

- **Done:** 4 new gates in `p3/thresholds.py`: 8 s minimum track duration; slow-speed check for surface_gasping; p90 cap for bottom_sitting/lethargy; per-step turn angle for erratic. Before/after numbers are in `p3/CALIBRATION.md`.
- **Mixkit, `REAL=perception,behavior,fusion`:** alerts 399 -> 1. Only `mixkit_14490` keeps 1 `erratic_swimming` alert. 10051, 10274, 17950, 16153 and 4021 are clean.
- **Seed F1:** unchanged at 1.0 with mock tracks (`REAL=behavior,fusion`, the P3 handoff gate). With real P2 it drops to 0.947 (recall 0.9). The seed erratic fish is missed because P2 splits it into two tracks of 5 to 6 s with ID swaps, so it looks like the clutter tracks. Keeping it means only 2 of 6 Mixkit clips are clean; we chose fewer false alarms (decision 2026-11-30). This should recover once P2 fixes fragmentation.
- **Root cause is track quality:** P2 reports a median of 19 to 49 boxes per frame on 10274 (one lionfish), 14490 and 10051, many on rocks, plants and gravel. Camera motion is minor: on 10051 shared motion is 0.014/s vs 0.30/s per-track speed. Sent to P2: `questions/to-p2/20261130-1046-p3-to-p2-mixkit-healthy-clips-p2-boxes-background.md`.
- **With `REAL=all`** the P4 visual labels still fire on 10051, 10274 and 14490 (white_spots, fin_damage, fungus_patch), probably on crops of the same clutter boxes. Not a P3 threshold. P3 sent P4 an FYI with snapshot evidence: `questions/to-p4/20261130-1058-p3-to-p4-mixkit-visual-false-alarms-are-likely-on.md`.
- **Also done:** ID-flicker merge in `AlertFusion` (FHA alerts 49 -> 41), so P3-10 is complete. Handoff for everyone: `p3/HANDOFF.md`.
