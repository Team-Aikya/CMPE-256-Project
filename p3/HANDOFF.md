# P3 handoff: behavior analysis and alert fusion

## Status

P3-01 to P3-10 are done. `STRICT=1 make test-p3` (50 tests), `make test-integration MEMBER=p3`
(11) and `make test-all` (114) pass. Thresholds and the reason for every change are in
`p3/thresholds.py` and `p3/CALIBRATION.md`. P3's scope is in `p3/TODO.md`.

## What P3 provides

| stage | class | registry | signature |
|---|---|---|---|
| behavior | `p3.behavior.BehaviorAnalyzer` | `REAL=behavior` (or `REAL=p3`) | `run(clip, tracks) -> list[Finding]` |
| fusion | `p3.fusion.AlertFusion` | `REAL=fusion` (or `REAL=p3`) | `run(clip, tracks, findings) -> Report` |

**Behavior findings** (`kind="behavior"`, `source="p3.behavior"`): `surface_gasping`, `bottom_sitting`,
`lethargy`, `erratic_swimming`, `isolation`. Each has `track_id`, `confidence`, a time window,
and `evidence` with the features and thresholds that fired, so you can show why.
- Tracks shorter than 8 s are not judged (`MIN_TRACK_DURATION_S`); most of these are tracker fragments.
- With `clip.meta["view"] == "top_down"`, `surface_gasping` and `bottom_sitting` are never emitted, since image y is not water depth.

**Fusion** groups findings by label and track, merges overlapping windows, sets severity
(`p3/policy.py`), and adds a confidence bonus when independent sources agree. It escalates to
`critical` when a behavior and a visual finding hit the same track at the same time, and drops
alerts below `ALERT_MIN_CONF = 0.35`. It merges alerts from tracks that are one fish split by
ID flicker (`Alert.meta["flicker_merged"]`). Alerts are ranked by severity, then confidence,
then label. `Report.findings` is the unchanged input. Messages are rule-based templates (no
LLM), say "possible" rather than diagnose, and carry `Alert.meta["disclaimer"]`. Neither stage
raises; bad input gives `[]` or an empty `Report`.

## How to run

```sh
STRICT=1 make test-p3
make test-integration MEMBER=p3
REAL=behavior,fusion make eval            # P3 against ground-truth (mock) tracks
REAL=perception,behavior,fusion make eval # P3 on P2's real tracks
REAL=all make eval
```

Real clips are gitignored. You need `resources/videos/fha_mtt/clips/` (`fha_clips.zip`) and
`resources/videos/mixkit_aquarium/clips/` (`mixkit_clips.zip`), both on the team Drive.

## Current numbers (2026-11-30, `develop` at `69f92fb` plus this branch)

| check | result |
|---|---|
| Seed micro P/R/F1, mock tracks | 1.0 / 1.0 / 1.0, false-alarm rate 0 |
| Seed micro P/R/F1, real P2 tracks (and `REAL=all`) | 1.0 / 0.9 / 0.947: the seed `erratic_swimming` fish is missed |
| Healthy Mixkit clips with 0 P3 alerts (real P2) | 5 of 6 (was 1 of 6); `mixkit_14490` keeps 1 `erratic_swimming` |
| Healthy Mixkit clips with 0 alerts, `REAL=all` | 3 of 6: P4 visual labels fire on 10051, 10274, 14490 |
| FHA-MTT top-down clips | unlabeled, not scored; 41 alerts, mostly `lethargy` |

## Known limits

- **Seed erratic fish under real P2.** P2 splits it into two tracks (0 to 5.2 s and 6.0 to 11.8 s)
  with ID swaps, so it fails the 8 s minimum and the 1.5 rad/step turn gate. We traded it for
  fewer false alarms on healthy clips (decision 2026-11-30). It should come back once P2 keeps
  that fish on one track.
- **Clutter tracks.** On busy side-view tanks P2 boxes rocks, gravel and plants. P3's gates hide most
  of the resulting alerts, but erratic swimming on short, jumpy clutter tracks can still slip
  through (14490).
- **FHA lethargy is unvalidated.** Some of these fish are probably healthy carp resting along the
  tub wall. `LETHARGY_ABS` needs healthy labels on top-down clips before it can be tuned.
- **Not used yet:** `Box.conf`. P2 marks interpolated boxes with lower confidence, but P3 treats all
  boxes the same.
- **Motion only.** Behavior is judged from box centres. A naturally slow species, such as a drifting
  lionfish, can look lethargic if it is filmed long enough.

## What others can rely on, and what P3 needs

- **P1:** show `Alert.message`, `severity`, `t_start`/`t_end`, `track_ids` and `meta["disclaimer"]`. A
  merged alert can list several track ids. Please re-run `REAL=all make eval` after P2's next
  change. P3 has already told P4 about the visual false alarms.
- **P2:** please cut clutter boxes on side-view tanks and keep the seed erratic fish on one track.
  See `questions/to-p2/20261130-1046-p3-to-p2-mixkit-healthy-clips-p2-boxes-background.md`.
  P3 will re-run the Mixkit and seed checks when that lands.
- **P4:** fusion escalates on track overlap, so visual findings need the right `track_id`. On the
  healthy Mixkit clips your labels probably fire on crops of clutter boxes. See
  `questions/to-p4/20261130-1058-p3-to-p4-mixkit-visual-false-alarms-are-likely-on.md`.
