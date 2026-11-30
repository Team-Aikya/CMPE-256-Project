# P3 calibration notes

All thresholds live in `p3/thresholds.py`. This file records why they changed and
what `make eval` reported before and after each change.

## Seed benchmark (P3-06)

Thresholds marked "seed-calibrated" in `p3/thresholds.py` (`SLOW`, `LETHARGY_REL`,
`ISO_DIST`) were set so every seed clip yields its expected behavior labels and
`normal_baseline` yields none. The seed clips are synthetic; this proves the
plumbing, not real accuracy.

## 2026-11-29: top-down view (real FHA-MTT clips)

**Why.** The 10 FHA-MTT clips (`resources/videos/fha_mtt/clips/`, `clip.meta["view"] ==
"top_down"`) film the tub from above. Image y is not water depth, so the top and
bottom image bands are tub walls, not the surface or floor
(`questions/to-p3/20261124-1930-p1-to-p3-top-down-...`).

**Change.**
- New `DEPTHLESS_VIEWS = ("top_down",)` and `DEPTH_ZONE_LABELS = ("surface_gasping",
  "bottom_sitting")` in `p3/thresholds.py`. `BehaviorAnalyzer` never emits the depth-zone
  labels for a depthless view. Clips without a `view` key (all seed clips) are side view
  and behave exactly as before.
- `lethargy` normally excludes fish that are surface-gasping or bottom-sitting (the more
  specific label wins). In a depthless view those zones mean nothing, so a slow fish is
  judged the same wherever it is in the frame. Without this, whether a slow fish was
  flagged depended only on its distance from the image edge.
- No numeric threshold changed.
- Tests: `p3/tests/test_view.py`.

**Results** (`REAL=perception,behavior,fusion make eval`, P4 disease mocked, P2 perception
from `develop` at `7faf936`).

Seed benchmark, before and after: micro P/R/F1 (1.0, 1.0, 1.0), false-alarm rate on
normal clips 0.0, stage errors 0. Unchanged.

Real clips: behavior findings per label, summed over all 10 clips (clips with at least
one alert in brackets). Each finding became exactly one alert.

| label | before | after |
|---|---|---|
| surface_gasping | 26 (7/10) | 0 (0/10) |
| bottom_sitting | 35 (9/10) | 0 (0/10) |
| lethargy | 22 (7/10) | 59 (10/10) |
| erratic_swimming | 0 (0/10) | 0 (0/10) |
| isolation | 5 (4/10) | 5 (4/10) |
| **total** | **88** | **64** |

Per clip, after (tracks / lethargy / isolation): `fha_949650_t60s` 26/9/1,
`fha_949650_t900s` 29/8/0, `fha_350761_t60s` 27/2/1, `fha_350761_t900s` 25/10/0,
`fha_751958_t60s` 26/6/0, `fha_751958_t900s` 23/8/0, `fha_152227_t60s` 21/5/0,
`fha_152227_t900s` 19/7/0, `fha_552263_t60s` 23/3/1, `fha_552263_t900s` 16/1/2.
Stage errors 0 on every clip.

**The lethargy rise.** 37 of the 59 lethargy findings are fish that the old rule excluded
only because they sat in an image-edge band. They are mostly long tracks (median 16.6 s,
range 3.4 to 29.8 s) with median speed about 0.010 against a group median of about 0.028
normalized units/s; 58 of 59 hit the absolute threshold `LETHARGY_ABS = 0.015`.

**Visual check (2026-11-29).** Six lethargy tracks have median speed exactly 0, all near a
frame corner (`fha_949650_t60s` tracks 23 and 24, `fha_949650_t900s` 28, `fha_350761_t900s` 1
and 17, `fha_152227_t60s` 2). Frames from the middle of each track show **real fish resting
along the tub wall**, not clutter. Track 23 boxes two fish together and track 28 covers only
part of a fish, both known P2 limits (`p2/LIMITS.md`). So at least some of these lethargy alerts are
probably healthy carp resting, which points to the current `LETHARGY_ABS` being too
sensitive for this footage. That is the reason to tune once healthy labels exist.

**Status: unvalidated.** The clips are unlabeled (`resources/benchmark/real_clips.json`),
and P2 still reports 16 to 30 tracks for about 15 fish (`p2/LIMITS.md`), so we cannot tell
real lethargy from resting fish, tracker fragments, or static false detections.
`lethargy`, `erratic_swimming` and `isolation` alerts on these clips are not counted as
right or wrong.

## 2026-11-30: healthy Mixkit side-view clips (P3-10)

**Why.** P1 labeled 6 Mixkit stock clips as healthy (`normal: true` in
`resources/benchmark/real_clips.json`, `questions/to-p3/20261129-2106-...`). Target from P1:
0 false alarms on at least 4 of the 6, without losing seed F1. Clips: P1's `mixkit_clips.zip`
(team Drive), unzipped to `resources/videos/mixkit_aquarium/clips/`. P2 perception from
`develop` at `69f92fb`. Frames were checked by eye with P2's boxes drawn on them.

**Diagnosis.**
- **P2 boxes background clutter.** Median boxes per frame: `mixkit_10274` (one lionfish, a
  second partly visible) 19, `mixkit_14490` 49, `mixkit_10051` 35, `mixkit_4021` 11. Many sit
  on rocks, gravel, plants and coral, and real fish are cut into fin-sized pieces. Tracks hop
  between blobs, so they are short (median about 5.5 s) and look fast and turny. Static
  clutter looks like a resting fish.
- **Seed thresholds assume a calm synthetic tank.** Healthy real fish cruise at 0.1 to 0.4
  normalized units/s (seed: 0.08). So a fast fish near the top of the frame counted as
  "surface gasping", and a fish slow *relative to a fast group* counted as lethargic even while
  it darted (p90 speed 0.3 to 0.9).
- **Camera motion** (10051, 16153) is minor. The median motion shared by all tracks is
  0.014/s on 10051 against 0.30/s per-track speed. On 16153 it is close to fish speed
  (0.042 vs 0.043), but that clip has no alerts after the changes below.

**Changes** (all in `p3/thresholds.py`, tests in `p3/tests/test_real_calibration.py`):

| threshold | value | reason |
|---|---|---|
| `MIN_TRACK_DURATION_S` | 8.0 s | A behavior needs sustained evidence; shorter tracks are mostly ID fragments. Seed tracks are 11.8 s. |
| `GASP_MAX_SPEED` | 0.04 | A gasping fish hangs at the surface (seed gasper: 0.016). A fish swimming past the top of the frame is not gasping. |
| `SLOW_P90` | 0.10 | `bottom_sitting` and `lethargy` now also need a low 90th-percentile speed: a resting fish does not burst. The seed jitter test gives p90 about 0.05, a 2x margin. |
| `ERRATIC_TURN_PER_STEP` | 1.50 rad | New feature `mean_turn_per_step`. Rad/s grows with frame rate under box jitter; the angle per step does not. The seed erratic fish scores 1.64 to 1.77 over 50 jitter seeds; clutter tracks mostly score below 1.5. |

Every gate is needed: removing any one of them leaves at most 3 clean clips.

**Results, Mixkit** (`REAL=perception,behavior,fusion`, P4 mocked). Behavior findings summed
over the 6 clips (clips with at least one finding in brackets):

| label | before | after |
|---|---|---|
| surface_gasping | 22 (5/6) | 0 (0/6) |
| bottom_sitting | 14 (4/6) | 0 (0/6) |
| lethargy | 51 (4/6) | 0 (0/6) |
| erratic_swimming | 310 (4/6) | 1 (1/6) |
| isolation | 3 (3/6) | 0 (0/6) |
| **clips with 0 alerts** | **1/6** | **5/6** |

Alerts per clip, before -> after: `mixkit_10051` 135 -> 0, `mixkit_10274` 74 -> 0,
`mixkit_14490` 164 -> 1 (erratic_swimming), `mixkit_17950` 0 -> 0, `mixkit_16153` 2 -> 0,
`mixkit_4021` 24 -> 0.

**Results, seed** (micro P/R/F1; false-alarm rate 0 and 0 stage errors throughout):

| mode | before | after |
|---|---|---|
| `REAL=behavior,fusion` (mock tracks; P3 handoff gate) | 1.0 / 1.0 / 1.0 | 1.0 / 1.0 / 1.0 |
| `REAL=perception,behavior,fusion` | 1.0 / 1.0 / 1.0 | 1.0 / 0.9 / 0.947 |
| `REAL=all` | 1.0 / 1.0 / 1.0 | 1.0 / 0.9 / 0.947 |

The jitter/drop robustness test still passes on 10/10 seed clips.

**Known trade-off (decided 2026-11-30).** With real P2 tracks, the seed `erratic_swimming`
fish is split into two tracks (0 to 5.2 s and 6.0 to 11.8 s), and ID swaps with neighbours
dilute its turning to 1.11 to 1.15 rad/step. That looks like the Mixkit clutter tracks, so
the gate above misses it. The alternative (5 s erratic minimum, 1.1 rad/step) keeps seed F1
at 1.0 in every mode, but only 2 of 6 Mixkit clips are clean. Every setting in between
behaves the same way. We chose fewer false alarms, which is also the P3-10 priority. Fixing
P2's fragmentation should bring the seed erratic fish back. Asked in
`questions/to-p2/20261130-1046-p3-to-p2-mixkit-healthy-clips-p2-boxes-background.md`.

**Other effects.** FHA-MTT top-down clips (unlabeled, not scored): lethargy 63 -> 45
findings (still 10/10 clips), isolation 4 -> 3. With `REAL=all`, P4 visual labels
(white_spots, fin_damage, fungus_patch) still fire on 10051, 10274 and 14490, probably on
crops of the same clutter boxes; that is outside P3.

## 2026-11-30: ID-flicker merge (P3-10)

**Why.** P2 can end a track and restart the same fish under a new ID, or put two boxes on one
fish (`p2/HANDOFF.md`, `p2/LIMITS.md`). Each piece then raised its own alert for the same
fish.

**Change.** `AlertFusion` merges alerts with the same label when their tracks look like one
fish. Either they overlap in time with a median centre distance of at most `FLICKER_MAX_DIST =
0.08` (about one fish length), or one starts at most `FLICKER_MAX_GAP_S = 2.0` s after the
other ends, within the same distance. The merged alert lists all track ids, spans both
windows, and keeps the higher severity and confidence. `Alert.meta["flicker_merged"]` marks
it. `Report.findings` is unchanged. Tests: `p3/tests/test_flicker.py`.

**Results.** Seed micro F1 is unchanged in every mode (no seed clip has a split behavior
track). Mixkit alerts are unchanged (1 in total). FHA-MTT alerts dropped 49 -> 41, with the
biggest drop on `fha_949650_t60s` (9 -> 5). `make test-all`: 114 passed.

## Still open for P3-10

- Re-run the Mixkit and seed checks once P2 fixes clutter and fragmentation. Then check that
  the seed erratic fish fires again under real P2.
- `LETHARGY_ABS` / `ISO_DIST` for the top-down FHA clips still need healthy labels there.
- Use `Box.conf`: P2 gives interpolated (not directly detected) boxes reduced confidence, but
  P3 features currently treat every box the same.
