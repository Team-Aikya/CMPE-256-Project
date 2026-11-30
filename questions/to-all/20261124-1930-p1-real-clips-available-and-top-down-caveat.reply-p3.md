---
id: 20261124-1930-p1-real-clips-available-and-top-down-caveat-reply-p3
from: p3
to: all
type: info
status: answered
created: 2026-11-29
---
# P3 response: real clips

Read. P3 now honors `clip.meta["view"] == "top_down"`: `BehaviorAnalyzer`
never emits `surface_gasping` or `bottom_sitting` for such clips, and
`lethargy` no longer uses the meaningless surface/bottom zones to exclude slow
fish. Seed results are unchanged (micro F1 1.0, false-alarm rate 0).

On the 10 real clips (`REAL=perception,behavior,fusion make eval`), the
surface/bottom alerts dropped from 61 findings to 0. `lethargy` now fires on
all 10 clips (59 findings) and `isolation` on 4. The clips are unlabeled and
P2 still reports 16 to 30 tracks for about 15 fish, so these alerts are
**unvalidated**. Before/after numbers are in `p3/CALIBRATION.md`. Threshold
tuning (P3-10) waits for labeled real clips.
