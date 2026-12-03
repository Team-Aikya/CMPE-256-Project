# P2 TODO: Perception (fish detection + tracking)

## Role
**P2 turns a video into clean per-fish tracks.** One sentence goal: given a `Clip`, return a `TrackSet` where every fish has a stable `track_id` and a normalized box per frame it is visible, never raising.

## Inputs
- `core.schemas.Clip` via `core.video.iter_frames(clip, stride)` (use `clip.iter_frames(stride)`). Seed clips render synthetic frames; real clips come from `resources/videos/` (heavy, via P1).
- Ground truth for scoring your tracker on seed clips: `core.mocks.MockPerception().run(clip)` (the GT `TrackSet`). Use it ONLY in your own tests/eval, never inside `Perception`.
- Optional external weights (e.g. a YOLO fish model) placed in `p2/weights/` (gitignored).

## Outputs
- `p2/perception.py` exposing `class Perception(core.interfaces.Perception)` with `run(self, clip: Clip) -> TrackSet`.
- `TrackSet.clip_id == clip.clip_id`; each `FishTrack.boxes` sorted, strictly ascending `frame_idx`; boxes normalized, `0<=x1<=x2<=1`, `0<=y1<=y2<=1`; `Box.t = frame_idx / clip.fps`; `Box.conf` in 0..1; `track_id` unique ints.
- `TrackSet.meta` = `{"detector": "<name>", "stride": int, "n_frames_processed": int}`.
- Your own notes/metrics: `data/p2/` (gitignored), e.g. `data/p2/tracking.md`.

## Tasks (in dependency order)
- [x] **P2-01** Skeleton class (do this first, merge early so others can switch to real)
  - Files: `p2/perception.py`, `p2/config.py`, `p2/tests/test_perception_contract.py`.
  - Behavior: `Perception.run` returns `TrackSet(clip_id=clip.clip_id)` empty for now; `p2/config.py` holds every threshold in one dict-like module (`TARGET_FPS=5`, `MAX_SIDE=640`, `MIN_TRACK_LEN=5`, `MAX_GAP=8`, ...).
  - Acceptance: `make test-p2` passes (no skips); `make test-integration MEMBER=p2` green.
- [x] **P2-02** Frame sampling and preprocessing
  - Files: `p2/preprocess.py`, test `p2/tests/test_preprocess.py`.
  - Behavior: `stride_for(clip, target_fps) -> int` (never 0; `ceil(clip.fps/target_fps)`), `prepare(frame, max_side) -> frame_small` (resize keeping aspect). Reads frames only through `clip.iter_frames(stride)`.
  - Acceptance: unit tests for stride at fps 5/25/30/60 and for odd fps (0, NaN-like negatives return stride 1).
- [x] **P2-03** Detector (classical baseline first)
  - Files: `p2/detector.py`, test `p2/tests/test_detector.py`.
  - Behavior: `class FishDetector` with `detect(frame) -> list[Detection]`, `Detection = (x1, y1, x2, y2, conf)` normalized. Baseline: background subtraction (e.g. OpenCV MOG2/KNN) plus morphology and contour size filter. **Critical:** fish that sit still (bottom-sitting, lethargic) must NOT vanish into the background. Use a very slow learning rate, or hybrid with a colour/contrast saliency step, or a periodic median background. P3 depends on stationary fish staying detected.
  - Optional upgrade: swap in a pretrained/fine-tuned detector behind the same `detect()` if it beats the baseline on real clips (record the choice in `TrackSet.meta["detector"]`).
  - Acceptance: on seed clips, with GT from `MockPerception`, detection recall >= 0.80 at IoU >= 0.3 averaged over all seed clips, **and** >= 0.70 on `bottom_sitting` and `lethargy` clips specifically.
- [x] **P2-04** Tracker
  - Files: `p2/tracker.py`, test `p2/tests/test_tracker.py`.
  - Behavior: `class FishTracker` with `update(detections, frame_idx, t) -> None` and `finish() -> list[FishTrack]`. IoU plus centroid-distance association (Hungarian via scipy is fine, add to `p2/requirements.txt`), constant-velocity prediction, `MAX_GAP` frames of tolerance, drop tracks shorter than `MIN_TRACK_LEN`, fill the gap by linear interpolation so `frame_idx` stays consistent (only inside the processed stride grid).
  - Acceptance: on seed clips, number of tracks within +-1 of the GT fish count on at least 8 of 10 clips; mean ID switches <= 2 per clip.
- [x] **P2-05** Assemble `Perception.run`
  - Files: `p2/perception.py`.
  - Behavior: iterate frames with the stride, detect, track, convert to `TrackSet` with meta. Wrap the whole body so any internal error returns an empty valid `TrackSet` (log the message into `meta["error"]`). Re-number track ids from 1. Clamp boxes to [0,1].
  - Acceptance: `STRICT=1 make test-p2` green; `make test-integration MEMBER=p2` green; `REAL=perception make eval` runs without stage errors.
- [x] **P2-06** Real-video robustness (all 16 local real clips run; known accuracy limits in `p2/LIMITS.md`)
  - Files: `p2/config.py`, `p2/detector.py`, tests as needed (use small synthetic perturbations; do not commit videos).
  - Behavior: handle water-surface glare/reflections, plants/decoration (static clutter should be ignored), lighting change (slow), camera noise, different resolutions/fps, vertical videos, a video with no fish (return empty). Document known failure modes in `p2/LIMITS.md`.
  - Acceptance: run on every real clip P1 provides in `resources/videos/`; write `data/p2/tracking.md` with per-clip track count, mean track length, and 3 hand-checked screenshots described in text. No exceptions on any file.
- [x] **P2-07** Own evaluation script
  - Files: `p2/eval_tracking.py`.
  - Behavior: `python -m p2.eval_tracking` scores detection recall/precision, ID switches and track fragmentation against seed GT, writes `data/p2/tracking.md`. (This is an internal tool; the project scorecard stays with P1.)
  - Acceptance: file exists, runs offline in < 2 minutes, numbers match the thresholds in P2-03/P2-04.
- [x] **P2-08** Speed budget
  - Files: `p2/config.py`, `p2/perception.py`.
  - Behavior: process >= 5 frames/s of a 640px-wide video on a laptop CPU (no GPU required); expose `TARGET_FPS` and `MAX_SIDE` to tune.
  - Acceptance: measured time on a real or synthetic 60 s clip recorded in `data/p2/tracking.md`.

## DO NOT build
- Speed/zone features, behavior rules, isolation logic: **P3**.
- Crops, disease classification, snapshots: **P4**.
- Alert text, severity, confidence of alerts, ranking: **P3**.
- Annotated video renderer, CLI, UI, scorecard, video IO helpers, fixtures: **P1** (use `core.video`).
- Any change to `core/` or `tests/`.

## Handoff checklist (all must pass before merging to `develop`)
- [x] `STRICT=1 make test-p2` green
- [x] `make test-integration MEMBER=p2` green
- [x] `REAL=perception make eval` runs with 0 stage errors
- [x] all P2-xx boxes above ticked
- [x] `p2/requirements.txt` lists every extra library you import; `make setup` works from a clean clone
- [x] `p2/LIMITS.md` written (known failure modes)
- [x] only P2-owned code and permitted mailbox files changed; no weights/videos committed
- [x] open questions addressed to P2 answered

## Cross-references
- **P3 (`p3/TODO.md`)** expects: stable track ids, boxes for stationary fish, `Box.t` in seconds, tracks that may have gaps of up to `MAX_GAP` frames. P3's `BehaviorAnalyzer.run(clip, tracks)` consumes your `TrackSet`.
- **P4 (`p4/TODO.md`)** expects: tight-ish boxes that include the whole fish body (it crops with `core.video.crop_box`, pad 0.1), and `Box.conf` as detection confidence.
- **P1 (`p1/TODO.md`)** renders your boxes in the annotated video and runs your class through `Pipeline`; it provides real videos (P1-02) and ground-truth labels for them (P1-03).
