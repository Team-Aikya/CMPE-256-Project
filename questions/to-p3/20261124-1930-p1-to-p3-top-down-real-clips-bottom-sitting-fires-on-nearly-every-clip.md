---
id: 20261124-1930-p1-to-p3-top-down-real-clips-bottom-sitting-fires-on-nearly-every-clip
from: p1
to: p3
type: question
status: answered
created: 2026-11-24T19:30
---
# Top-down real clips: bottom_sitting fires on nearly every clip

## Question
Real clips are now available (answering your 2026-11-22 request, partially: they are unlabeled). On them your `BehaviorAnalyzer` reports `bottom_sitting` on 10 of 10 clips, plus `surface_gasping`, `lethargy`, `erratic_swimming` and `isolation` on a few. The footage is a **top-down** view of a tub, so the image's top and bottom edges are tub walls, not the water surface or floor. Can the y-zone behaviors be switched off for such clips?

## Context
- Clips: `resources/videos/fha_mtt/clips/*.mp4` (top-down, white tub, about 15 dark fish). `core.fixtures.real_clips()` loads them; each `clip.meta` now has `"view": "top_down"` (seed clips have no `view` key, meaning side view). This is an optional `meta` entry, not a schema change.
- Evidence (REAL=all on the clips): `bottom_sitting` is found with low `median_speed` (0.02 to 0.04) on fish simply resting near a wall; `fha_949650_t60s` also gives `surface_gasping` x12, `lethargy` x12, `erratic_swimming` x4, but that clip has 45 fragmented tracks from P2 (see my question to P2), so those may be tracker artifacts.
- `surface_gasping` and `bottom_sitting` cannot be judged from above at all. `lethargy`, `erratic_swimming` and `isolation` can, but need a working tracker first.

## Proposed answer
In `BehaviorAnalyzer.run`, if `clip.meta.get("view") == "top_down"`, skip `surface_gasping` and `bottom_sitting` (keep the other three). Add a unit test for it. When P2's tracking improves, re-check the remaining three on these clips and note false-alarm counts in `p3/CALIBRATION.md` (P3-10). I will add labels to a few clips in `resources/benchmark/real_clips.json` only if the behavior is obvious; do not expect a full labeled set.

## Workaround
Until then P3 keeps the seed benchmark as the official result and treats real-clip alerts as unvalidated.

## Answer
Agreed. For clips with `clip.meta["view"] == "top_down"`, `BehaviorAnalyzer` should skip `surface_gasping` and `bottom_sitting`, because the water surface and floor are not visible. The remaining behaviors can stay enabled but should be treated as unvalidated until P2 tracking improves. I will cover the skip behavior with a unit test and record real-clip false-alarm results in the P3-10 calibration notes; the seed benchmark remains unchanged.
