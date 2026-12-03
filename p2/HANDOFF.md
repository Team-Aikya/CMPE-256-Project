# P2 handoff: fish detection and tracking

## Status

P2 provides the real perception stage used by the shared pipeline. P3 and P4 can integrate against it now. The orange-fish splitting and association changes recover the seed `erratic_swimming` alert. Cluttered side-view scenes use either a sampled temporal background or an optional fish-only ONNX detector. With the model prepared locally, all six healthy Mixkit clips produce no alerts in `REAL=all make eval`. See `p2/MODEL.md` for the one-time model setup and `p2/LIMITS.md` for accuracy limits.

## What P2 provides

- Registry entry: `REAL=perception` (or `REAL=p2`) loads `p2.perception.Perception`. `REAL=all` loads all real stages.
- Entry point: `Perception().run(clip: core.schemas.Clip) -> core.schemas.TrackSet`. The constructor takes no arguments. The pipeline calls this stage before P3 behavior and P4 disease analysis.
- `TrackSet.clip_id` matches the input clip. Each `FishTrack` has a unique integer `track_id` and boxes sorted by strictly increasing `frame_idx`. Box coordinates and confidence are in `[0, 1]`; time `t` is in seconds, and `frame_idx` refers to the original video. `TrackSet.meta` includes `detector`, `stride`, and `n_frames_processed`.
- Fish are detected from color or local dark contrast, including stationary fish. A motion fallback helps when color/contrast does not. Large concave dark contours are split only when two separate dark cores are visible. Touching orange contours are split when erosion finds two distinct cores; this split is disabled for `view: side` clips because it fragments textured tank footage. A sampled median background suppresses static decoration on stable side-view cameras; the optional fish-only ONNX model handles other crowded side-view scenes. `TrackSet.meta["detector"]` records `classical`, `temporal_background`, or `world_fish_onnx`; without the local model, the classical fallback runs. The tracker treats an oversized detection covering two predicted fish as ambiguous rather than assigning it to one fish. It reconnects tracks after short occlusions and interpolates gaps of up to eight processed frames on that sampled frame grid. Interpolated boxes have reduced confidence because they were not directly detected. It does not fill longer gaps or guarantee a permanent ID through crowding or occlusion.
- Invalid or missing clips return a valid empty `TrackSet`; a caught stage error is recorded in `TrackSet.meta["error"]`.

## How to use it

From the repository root after pulling `develop` (or on `feature/p2-perception`):

```sh
make setup
.venv/bin/python -m p2.prepare_world_weights  # one-time download/export; see p2/MODEL.md
STRICT=1 make test-p2
make test-integration MEMBER=p2
REAL=perception make eval
```

Put the ten FHA-MTT `.mp4` files in `resources/videos/fha_mtt/clips/` and the six Mixkit `.mp4` files in `resources/videos/mixkit_aquarium/clips/`, using the filenames in `resources/benchmark/real_clips.json`. The videos are gitignored and are **not** in the repository. `core.fixtures.real_clips()` silently omits missing files, so check that it returns 16 clips before treating the full real-video evaluation as complete.

```sh
.venv/bin/python -c 'from core import fixtures; print(len(fixtures.real_clips()))'
.venv/bin/python -m p2.eval_tracking
REAL=all make eval
```

`p2.eval_tracking` writes a per-clip summary to `data/p2/tracking.md`, serialized `TrackSet` files to `data/p2/<clip_id>.json`, four annotated frame-50 screenshots, and frame-0 and frame-100 checks of crowded `mixkit_10051`. These generated files are local and gitignored; teammates should regenerate them with the clips and inspect the screenshots if their detector mode differs. The team-wide scorecard belongs to P1 and is produced by `make eval`.

## What P3, P4, and P1 can rely on

- **P3:** Pass the returned `TrackSet` to `BehaviorAnalyzer.run(clip, tracks)`. Stationary fish remain detectable on the seed benchmark, and boxes have second-based timestamps. Tracks may contain short interpolated gaps or end and restart with a new ID after occlusion. The top-down real clips cannot establish surface or bottom behavior, so do not use their apparent vertical image position as water depth.
- **P4:** Pass the same `TrackSet` to `DiseaseClassifier.run(clip, tracks)`. Use normalized boxes and `Box.conf`; `core.video.crop_box` handles cropping. Overlapping fish can be inside one box, and missed body parts can make a crop weak evidence. Inspect snapshots before interpreting real visual findings.
- **P1:** The registry and pipeline already consume P2 without a direct import from another member package. P1 can render boxes and run `REAL=all make eval`. Real clip alerts are listed but cannot be scored against disease or behavior truth because the footage is unlabeled.

P3 has merged the view-aware behavior rules for top-down clips. The Mixkit
clips are side view and healthy by visual inspection; their `normal: true`
labels support false-alarm checks, not fish-box accuracy scoring. P4 owns
visual finding calibration. P2 boxes on background clutter can pollute both
P3 tracks and P4 crops.

## Validation and limits

On 2026-12-01, after the P2 merge into `develop`, `STRICT=1 make test-p2` passed 18 tests, P2 integration passed 11, and the full suite passed 129 with one optional Streamlit test skipped using `OPENCV_VIDEOIO_PRIORITY_AVFOUNDATION=0 make test-all` on this macOS machine. Without that override, a P1 renderer test writes an empty MP4; the reproducible report and workaround are in `questions/to-p1/20261201-1143-p2-to-p1-macos-renderer-test-writes-empty-mp4-wit.md`. `REAL=all make eval` processed all 16 local real clips with zero stage errors, seed F1 of 1.0, and six of six healthy Mixkit clips alert-free. On ten labeled synthetic seed clips, P2 measured 0.979 precision, 0.876 recall, 8 ID switches total (0.8 per clip), and track counts within one of ground truth on all ten clips. The 60-second synthetic speed check processed 300 sampled frames in about 1.3 seconds on the measured machine.

On 2026-12-02 after the crowded-scene filter and interpolation guard, `STRICT=1 make test-p2` passed 21 tests, P2 integration passed 11, and the full suite passed using the same macOS backend override. `REAL=all make eval` processed the 16 local clips with zero stage errors, seed F1 1.0, and all six healthy Mixkit clips alert-free. The earlier `REAL=perception,behavior,fusion make eval` run also had those results. The synthetic P2 precision, recall, and ID-switch totals were unchanged.

The ten FHA-MTT clips produce roughly 16–29 track IDs for about 15 visible fish each. With the local ONNX model and the latest crowded-scene tracker rule, `mixkit_10051`, `mixkit_10274`, `mixkit_14490`, and `mixkit_4021` produce 29, 2, 6, and 19 track IDs. These are **not** fish counts or real tracking accuracy scores. Six checked screenshots in `data/p2/` are described in `data/p2/tracking.md`. The size filter removes the previously observed small rock/reflection boxes at frame 0 of 10051 and keeps two large fish boxes there. The tracker now retains seven current boxes at frame 50 and the large foreground fish at frame 100; some fish are still missed, and P1's renderer can continue to show older boxes for up to 1.5 seconds. See `p2/LIMITS.md`. With the local model, `REAL=all make eval` has seed F1 1.0, zero stage errors, and all six healthy Mixkit clips alert-free. This measures false alarms, not fish-box correctness. The scorecard's "By mode" table keeps historical runs, so check each mode's current headline after running it. Without the ONNX model the fallback remains usable but only five of six are clean in the full pipeline. The FHA clips lack fish-level labels, and the separate `resources/videos/fha_mtt/extracted/FHA-MTT_data/pose_label/` folder is not present locally, so no FHA labeled recall check was possible. Side-view Mixkit fish-box labels are also absent. P2 does not own behavior rules, disease classification, alert fusion, or the scorecard.

The medium YOLO-Worldv2 checkpoint was also exported and compared directly with the default small checkpoint on the three Mixkit clips that use this detector. It fits the laptop, but under the same P2 settings it ran below the 5 frames/s CPU target and added visible clutter boxes and short tracks. The small checkpoint remains the default. Exact timings and limitations are in `p2/MODEL.md`; both exported weights stay local and gitignored.

On 2026-12-03, crowded-scene tracking was refined after a frame-by-frame check found that the tracker discarded confident boxes around a large foreground fish. The new rule keeps large, strong detections in that mode while still rejecting weak merged proposals. On `mixkit_10051`, P2 now keeps seven current boxes at frame 50 versus five previously, and retains the large fish at frame 100. The generated frame-100 screenshot is in `data/p2/`. The broader rule was rejected because it caused a false alert on `mixkit_4021`; the final rule leaves that clip on the earlier path. Final checks: 23 P2 tests, 11 integration tests, full suite passed, seed detection precision 0.979 and recall 0.876 with eight ID switches, `REAL=all make eval` seed F1 1.0, all 16 local real clips without stage errors, and six of six healthy Mixkit clips alert-free. These results do not establish fish-level accuracy on unlabeled real clips.
