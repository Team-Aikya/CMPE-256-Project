# P3 TODO: Behavior analysis + alert fusion

## Role
**P3 decides what the fish are doing wrong and what the user is told.** One sentence goal: turn fish tracks into behavior findings, and turn all findings (behavior + visual) into ranked, explained alerts with severity and confidence, never raising.

## Inputs
- `core.schemas.TrackSet` (from P2, or from the mock = ground-truth tracks on seed clips) and `core.schemas.Clip` (fps, duration).
- `list[Finding]` of kind `"visual"` produced by P4 (mock: `core.mocks.MockDiseaseClassifier`), passed to your fusion by `core.orchestrator.Pipeline`.
- `core.labels` (vocabulary, descriptions) and seed clips `core.fixtures.seed_clips()` with `clip.meta["expected"]`.

## Outputs
- `p3/behavior.py`: `class BehaviorAnalyzer(core.interfaces.BehaviorAnalyzer)`, `run(self, clip, tracks) -> list[Finding]`. Only `kind="behavior"` findings and only labels in `core.labels.BEHAVIOR_LABELS`. `track_id` must be one of the tracks you were given (or `None` for group-level findings). `source="p3.behavior"`.
- `p3/fusion.py`: `class AlertFusion(core.interfaces.AlertFusion)`, `run(self, clip, tracks, findings) -> Report`. `Report.alerts` ranked by severity desc then confidence desc; `Report.findings` = the input findings unchanged; `Report.n_tracks = len(tracks.tracks)`.
- `p3/thresholds.py`: every threshold in ONE documented module.

## Tasks (in dependency order)
- [x] **P3-01** Skeleton classes (merge early)
  - Files: `p3/behavior.py`, `p3/fusion.py`, `p3/thresholds.py`, `p3/tests/test_skeleton.py`.
  - Behavior: `BehaviorAnalyzer.run` returns `[]`; `AlertFusion.run` returns a valid `Report` with no alerts.
  - Acceptance: `make test-p3` passes without skips; `make test-integration MEMBER=p3` green.
- [x] **P3-02** Per-track features
  - Files: `p3/features.py`, `p3/tests/test_features.py`.
  - Behavior: `track_features(track, clip) -> dict` with: `duration_s`, `n_boxes`, `speed_series` (normalized units per second, smoothed with a short moving median, handles gaps by using the real `t` difference), `median_speed`, `p90_speed`, `frac_top` (fraction of time centre `cy < ZONE_TOP`), `frac_bottom` (`cy > ZONE_BOTTOM`), `heading_change_rate` (rad/s), `mean_cx`, `mean_cy`. Tracks with fewer than `MIN_BOXES` return `{"too_short": True}`.
  - Acceptance: unit tests on hand-built tracks (stationary, straight line, zig-zag, 1-box, empty) give the expected numbers within 1e-6.
- [x] **P3-03** Group features
  - Files: `p3/features.py`, test `p3/tests/test_group.py`.
  - Behavior: `group_features(tracks, clip) -> dict` giving, per track, `mean_nn_distance` (mean distance to the nearest other fish over frames where both exist), and the group's `median_speed`. Needs >= 3 tracks, otherwise isolation is not evaluated.
  - Acceptance: unit test with 4 clustered + 1 far fish gives the far fish the largest `mean_nn_distance`.
- [x] **P3-04** Behavior rules
  - Files: `p3/rules.py`, `p3/thresholds.py`, `p3/tests/test_rules.py`.
  - Behavior (starting definitions, calibrate in P3-06): `surface_gasping` = `frac_top >= 0.6` and sustained >= `MIN_DURATION_S`; `bottom_sitting` = `frac_bottom >= 0.7` and `median_speed <= SLOW`; `lethargy` = `median_speed <= LETHARGY_ABS` or `<= LETHARGY_REL * group_median_speed`, and not bottom-sitting; `erratic_swimming` = `p90_speed >= FAST` and `heading_change_rate >= TURNY`; `isolation` = `mean_nn_distance >= ISO_DIST` for >= 60% of time, only when >= 3 tracks. Each rule returns `(fired: bool, score: 0..1, evidence: dict, t_start, t_end)`; score maps the margin over the threshold to 0..1 (never exactly 0 or 1 unless extreme).
  - Acceptance: each rule has a positive and a negative unit test on hand-built tracks.
- [x] **P3-05** `BehaviorAnalyzer.run`
  - Files: `p3/behavior.py`.
  - Behavior: compute features, apply all rules, emit `Finding(kind="behavior", label, track_id, confidence=score, t_start, t_end, evidence=<metrics>, source="p3.behavior")`. Merge windows of the same label+track. A label never fires twice for the same track with overlapping windows. Short or empty tracks produce nothing. Never raises (wrap and return `[]`).
  - Acceptance: `STRICT=1 make test-p3` contract part passes.
- [x] **P3-06** Calibrate on the seed benchmark
  - Files: `p3/thresholds.py`, `p3/tests/test_seed_behavior.py`.
  - Behavior: using the real analyzer on ground-truth tracks of all seed clips, set thresholds so each behavior clip yields its expected behavior label on the expected fish, and `normal_baseline` yields none.
  - Acceptance: test asserts per-clip label sets equal `clip.meta["expected"]` behavior labels (label level) for all 10 seed clips. Also add a robustness test: add Gaussian jitter (sigma 0.004 normalized) to boxes, and drop 10% of boxes at random (seeded); results unchanged on at least 8 of the 10 clips.
- [x] **P3-07** Alert fusion core
  - Files: `p3/fusion.py`, `p3/policy.py`, `p3/tests/test_fusion.py`.
  - Behavior: group findings by `(label, track_id)`, merge overlapping windows, then create one `Alert` per group with `t_start/t_end` of the merged window, `track_ids`, `evidence = {"n_findings": n, "sources": [...]}`. Severity from `p3/policy.py` (starting table: `surface_gasping` critical; `bottom_sitting`, `lethargy`, `erratic_swimming`, `white_spots`, `fin_damage`, `fungus_patch` warning; `isolation` info). **Escalation:** a behavior alert and a visual alert on the SAME track with overlapping time raise both to `critical` and add a combined note in the message. Alert confidence = max finding confidence, +0.1 (cap 1.0) when two independent sources agree. Drop alerts with confidence < `ALERT_MIN_CONF` (in `thresholds.py`, start 0.35). Sort: severity desc, confidence desc, then label for stable order. Empty findings give a valid empty Report.
  - Acceptance: unit tests for merge, escalation, threshold drop, ordering, empty input, findings referencing a track that is not in `tracks` (keep the alert, do not crash).
- [x] **P3-08** Message text (rule-based, no LLM)
  - Files: `p3/messages.py`, test `p3/tests/test_messages.py`.
  - Behavior: `message_for(label, severity, track_ids, t_start, t_end) -> str` using templates, 1 to 2 sentences, includes time range `mm:ss-mm:ss`, a plain description, and one practical suggestion (e.g. check oxygenation/aeration for `surface_gasping`, check water parameters, consider quarantine and ask a vet/aquarium shop). Text must not claim a diagnosis; use "possible". Add a short fixed disclaimer field in `Alert.meta["disclaimer"]`.
  - Acceptance: every label in `core.labels.ALL_LABELS` has a template (test iterates all), no empty strings.
- [x] **P3-09** Fusion on seed clips end to end
  - Files: `p3/tests/test_seed_fusion.py`.
  - Behavior: run `BehaviorAnalyzer` (real) + `MockDiseaseClassifier` + `AlertFusion` (real) over all seed clips.
  - Acceptance: alert label sets equal expected `alert_labels`; `mixed_sick_fish` yields a `critical` alert; `normal_baseline` yields zero alerts.
- [x] **P3-10** Real-clip calibration
  - Files: `p3/thresholds.py`, notes in `p3/CALIBRATION.md`.
  - Behavior: when P1 provides labeled real clips and P2's real tracker works, run `REAL=perception,behavior make eval`, tune thresholds to reduce false alarms on healthy clips (priority: few false alarms over catching everything), tolerate ID flicker (merge findings of tracks that overlap in time and space). Document the final thresholds and the reason for each change.
  - Acceptance: `p3/CALIBRATION.md` has before/after numbers from `make eval`.
  - Status (2026-11-30): done. On the 6 healthy Mixkit clips, 5 have 0 P3 alerts (was 1). The ID-flicker merge is in `AlertFusion`. Before/after numbers are in `p3/CALIBRATION.md`. Known trade-off: seed F1 is 1.0 with mock tracks but 0.947 with real P2, because P2 splits the seed erratic fish (question sent to P2). Handoff: `p3/HANDOFF.md`.

## DO NOT build
- Detection, tracking, background subtraction, track-id logic: **P2**.
- Looking at pixels / crops / classifying disease, snapshots: **P4**.
- Annotated video, CLI, UI, scorecard, schemas, orchestrator, registry: **P1**.
- Any LLM call (the project has no LLM).
- Any change to `core/` or `tests/`.

## Handoff checklist (all must pass before merging to `develop`)
- [x] `STRICT=1 make test-p3` green
- [x] `make test-integration MEMBER=p3` green
- [x] `REAL=behavior,fusion make eval` runs with 0 stage errors, and false-alarm rate on `normal_baseline` is 0
- [x] all P3-xx boxes above ticked
- [x] `p3/requirements.txt` accurate; `make setup` works from a clean clone
- [x] every threshold lives in `p3/thresholds.py` with a one-line comment
- [x] no files changed outside `p3/` (plus the P3 reply file in `questions/to-all/`, as `questions/README.md` requires)
- [x] open questions addressed to P3 answered

## Cross-references
- **P2 (`p2/TODO.md`)** provides `TrackSet`: stable ids, normalized boxes, `Box.t` in seconds, gaps up to `MAX_GAP` frames, stationary fish stay tracked. If you see stationary fish vanishing, send P2 a question with the clip id.
- **P4 (`p4/TODO.md`)** provides visual `Finding`s with `kind="visual"`, `track_id`, `confidence`, `snapshot_path`. You never call P4; the `Pipeline` passes you its findings.
- **P1 (`p1/TODO.md`)** displays your `Report.alerts` (message, severity, time range) in the UI and scorecard, and provides labeled real clips (P1-03).
