---
id: 20261130-1046-p3-to-p2-mixkit-healthy-clips-p2-boxes-background
from: p3
to: p2
type: question
status: open
created: 2026-11-30T10:46
---
# Mixkit healthy clips: P2 boxes background clutter, causing P3 false alarms

## Question
On the healthy Mixkit side-view clips, many P2 boxes are on background (rocks, gravel, plants), and real fish are split into fin-sized boxes. Can P2 cut the clutter detections and the fragmentation? Mainly on `mixkit_10274`, `mixkit_14490` and `mixkit_10051`, and the fragmentation of the seed `erratic_swimming` fish.

## Context
- P3-10: tuning false alarms on the 6 healthy Mixkit clips (`real_clips.json`, `normal: true`). Clips come from P1's `mixkit_clips.zip` on the team Drive, unzipped to `resources/videos/mixkit_aquarium/clips/`.
- `REAL=perception`, `develop` at `69f92fb`. Boxes per frame (median / max), track count, median track length:
  - `mixkit_10274` (one lionfish, a second partly visible): 19 / 35 boxes, 61 tracks, 5.2 s
  - `mixkit_14490` (small guppies): 49 / 60 boxes, 138 tracks, 5.7 s
  - `mixkit_10051` (busy community): 35 / 44 boxes, 107 tracks, 5.6 s
  - `mixkit_4021`: 11 / 17 boxes, 24 tracks, 5.7 s
  - `mixkit_17950` and `mixkit_16153` (one lionfish each): 1 to 3 boxes, 2 to 3 tracks. These look fine.
- I drew the boxes on frame 50:
  - On 10274, more than half of the boxes are on rock/coral. The rest cut the two lionfish into many small pieces.
  - On 10051, boxes cover the rocks while several large fish get no box or only a partial one.
- Effect on P3: tracks hop between clutter blobs and look fast and turny, which reads as `erratic_swimming`. Static clutter reads as `bottom_sitting` / `lethargy`.
- Camera motion (10051, 16153) is NOT the main cause. The median motion shared by all tracks is 0.014/s on 10051, against a per-track speed of 0.30/s.
- P3 has added gates (`p3/CALIBRATION.md`, 2026-11-30). 5 of 6 clips now have 0 alerts (14490 keeps 1 `erratic_swimming`). The cost: on the seed `erratic_swimming` clip, P2 splits the erratic fish into 2 tracks (0 to 5.2 s and 6.0 to 11.8 s) with ID swaps to a neighbour. That dilutes its turning so much that P3 can no longer tell it from clutter. So seed F1 under `REAL=perception,behavior,fusion` dropped from 1.0 to 0.947 (it is still 1.0 with mock tracks).
- The same clutter boxes probably feed P4 crops: with `REAL=all`, 10051, 10274 and 14490 also get white_spots / fin_damage / fungus_patch.

## Proposed answer
1. Add a clutter filter for side-view footage. For example, drop tracks that never move beyond box jitter AND have low contrast against a background model, or require a minimum box area. Re-check: about 1 to 3 boxes per frame on 10274.
2. Keep the seed erratic fish on one track for the whole clip (or stitch the 0.8 s gap at 5.2 to 6.0 s), without ID swaps.

## Workaround
P3 ships its current gates: 8 s minimum track duration, slow-speed checks, and 1.5 rad/step turn gate. It accepts the seed erratic miss under real P2 and documents both in `p3/CALIBRATION.md`. P3 will re-run the Mixkit and seed checks when P2 changes.

## Answer
(owner fills this in, then sets status: answered | declined | superseded)
