# P1 TODO: Platform, harness, ingest, annotated video, UI, eval, integration

## Role
**P1 keeps the team unblocked and ships the demo.** One sentence goal: maintain the locked shared skeleton and harness, bring in real videos with ground truth, and deliver the user-facing demo (CLI, annotated video, UI) and the evaluation scorecard.

## Inputs
- `resources/` (human-supplied videos, images, course material).
- All stages through `core.registry.Registry` and `core.orchestrator.Pipeline` (mocks until real ones land).
- Questions in `questions/to-p1/` (SCHEMA-CHANGE and harness-bug requests).

## Outputs
- Maintained: `core/**`, `tests/**`, `scripts/**`, `Makefile`, `COMMON.md`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/common.mdc`, `questions/README.md`.
- `resources/SOURCES.md`, `resources/benchmark/real_clips.json` (labels for real clips).
- `p1/render.py`: `render_annotated(clip: Clip, tracks: TrackSet, report: Report, out_path: str) -> str`.
- `p1/cli.py`: `python -m p1.cli analyze <video> [--out data/out/<clip_id>/]`.
- `p1/app.py`: the UI (run with `streamlit run p1/app.py`).
- `data/scorecard.md` and `data/scorecard.json` from `make eval`.
- `docs/demo.md`: demo script and final-report figures list.

## Tasks (in dependency order)
- [ ] **P1-01** Kickoff and repo hygiene
  - Files: none new (verify skeleton).
  - Behavior: create the remote repo, push `main`, create `develop`, protect `main` (require PR, merge commits only), add teammates. On a fresh clone on each teammate's OS run `make setup && make test-harness`; fix portability bugs in `Makefile`/`scripts/`.
  - Acceptance: all four teammates report a green `make test-harness`; branch protection enabled.
- [ ] **P1-02** Video intake (datasets are already researched in `resources/SOURCES.md`; do not search again)
  - Files: `resources/SOURCES.md` (section D), `resources/videos/` (heavy, gitignored), COMMON.md section 5 table.
  - Behavior: run `python scripts/fetch_resources.py fetch fha_mtt` then `extract fha_mtt` (needs `brew install unar` or similar), open the extracted folder and write down its real layout (which files are healthy vs diseased, resolution, fps, duration) in SOURCES.md section A. Optionally add 3 to 5 Mixkit tank clips. Upload to the team drive and post the link in `questions/to-all/`. If FHA-MTT turns out unusable, fall back to the other candidates in SOURCES.md and record why.
  - Acceptance: >= 8 clips usable (>= 3 healthy, >= 5 abnormal or diseased, fixed camera, 10 to 60 s after trimming); SOURCES.md section D filled in; teammates can fetch the files.
  - Not your job: disease images (P4 downloads those, SOURCES.md section B/C).
- [x] **P1-03** Ground truth for real clips (done for 6 healthy Mixkit clips; FHA-MTT clips stay unlabeled, no ground truth exists for them)
  - Files: `resources/benchmark/real_clips.json`, additive loader `core.fixtures.real_clips()` (P1 may edit `core/`; additive only), tests in `tests/harness/`.
  - Behavior: for each real video: `{"clip_id", "path", "description", "expected": {"alert_labels": [...], "normal": bool, "windows": [{"label", "t_start", "t_end"}]}}` in the same shape as seed `expected`. Minimum labeling effort: take the healthy/diseased split from the dataset itself (FHA-MTT) and mark healthy clips `normal: true`; for diseased clips a person watches each clip once and writes the visible behavior (`lethargy`, `bottom_sitting`, ...) with rough times. Only keep clips where the behavior is obvious; skip clips where you cannot tell. `real_clips()` returns `Clip` objects via `core.video.clip_from_video` and silently skips videos that are not present locally.
  - Acceptance: `make test-harness` validates the JSON schema; `make eval` includes real clips when the videos exist.
- [x] **P1-04** Annotated video renderer
  - Files: `p1/render.py`, `p1/tests/test_render.py`.
  - Behavior: draw each track box with its id, colour by status (green normal, orange warning, red critical based on alerts covering that track and time), a banner with the active alert messages for the current time, and a timeline strip at the bottom. Reads frames via `clip.iter_frames()`, writes mp4 (`mp4v`) with the clip's fps. Handles empty clip (returns path of a valid, zero-frame-safe outcome: write nothing and return `""`).
  - Acceptance: on `mixed_sick_fish` with all mocks, output file exists with the right frame count; unit test checks that a pixel inside a critical track's box is reddish in a frame where its alert is active.
- [x] **P1-05** CLI
  - Files: `p1/cli.py`, `p1/__main__.py` optional, `p1/tests/test_cli.py`.
  - Behavior: `python -m p1.cli analyze VIDEO [--out DIR] [--real perception,behavior,...]` builds `Registry(real=...)`, runs `Pipeline`, writes `report.json`, `annotated.mp4`, and copies referenced snapshots to `DIR/snapshots/`; prints a readable alert summary. `--real` defaults to env `REAL`. Also accepts a seed id: `analyze seed:lethargy`.
  - Acceptance: test runs `analyze seed:mixed_sick_fish` with mocks and checks the three outputs exist and `report.json` round-trips through `Report.from_dict`.
- [x] **P1-06** UI
  - Files: `p1/app.py`, `p1/requirements.txt` (add the UI library).
  - Behavior: Streamlit page: pick a seed clip or upload a video; sidebar toggle per stage (mock/real, disabled with a message if the real class is missing); run button with progress; show the annotated video, an alert table (severity colour, label, time range, confidence, message), the snapshots from P4, the raw findings in an expander, and timings per stage. Show the disclaimer from alerts. No webcam.
  - Acceptance: starts without error with all mocks (`streamlit run p1/app.py`), a smoke test imports `p1.app` helper functions (keep logic in testable functions, not inline in the script).
- [x] **P1-07** Evaluation and scorecard
  - Files: `scripts/eval.py` (extend), `tests/harness/test_eval.py`.
  - Behavior: keep label-level matching; add per-clip time-window overlap for real clips (an alert counts if it overlaps a labeled window), false alarms per minute on healthy clips, processing speed (video seconds per wall second) per stage from `report.meta["timings_s"]`, and a results table by mode (`all mocks`, `REAL=all`) when run twice. Output stays `data/scorecard.md` + `.json`.
  - Acceptance: `make eval` with mocks scores micro-F1 = 1.0 on seed; a unit test with a deliberately wrong report lowers precision as expected.
- [ ] **P1-08** Contract stewardship
  - Files: `core/**`, `tests/**` as needed.
  - Behavior: answer SCHEMA-CHANGE and harness-bug questions within one working day; only additive optional fields; bump `SCHEMA_VERSION` minor on each addition; keep mocks and contract tests in sync; never break a member's green tests (run `make test-all` with mocks after every change).
  - Acceptance: log of accepted/declined changes in `questions/to-p1/` with statuses.
- [ ] **P1-09** Integration freeze
  - Files: none (process).
  - Behavior: merge member branches into `develop` one at a time (merge commits), run `make test-all` after each, then `make eval`; file questions to owners for failures with the failing test names.
  - Acceptance: `make test-all` green on `develop`; scorecard committed to the report (not to git).
- [x] **P1-10** Demo and report assets
  - Files: `docs/demo.md`.
  - Behavior: a 3-minute demo script (which clips, which alerts to show, what to say about limits), figures list for the final report (pipeline diagram, scorecard table, 3 annotated frames, failure cases from `p2/LIMITS.md` and `p4/LIMITS.md`), and a rehearsed fallback (all mocks) if a real stage fails live.
  - Acceptance: a dry run following `docs/demo.md` works from a clean clone.

## DO NOT build
- Fish detection/tracking: **P2**.
- Behavior rules, alert fusion, severity, alert text: **P3**.
- Disease classification, crops, snapshots, training: **P4**.
- A webcam/live mode, any LLM feature (out of scope).

## Handoff checklist (all must pass before merging to `develop`)
- [x] `STRICT=1 make test-p1` green (harness plus `p1/tests`)
- [x] `make test-integration MEMBER=p1` green
- [ ] all P1-xx boxes above ticked
- [ ] `make setup` works from a clean clone on every teammate's machine
- [ ] COMMON.md milestone dates and resource table are filled in and current
- [ ] no open questions in `questions/to-p1/`

## Cross-references
- **P2 (`p2/TODO.md`)**: you render its boxes; you provide real videos and labels. Class: `p2/perception.py:Perception`.
- **P3 (`p3/TODO.md`)**: you display its alerts and messages; you provide labeled real clips for its calibration. Classes: `p3/behavior.py:BehaviorAnalyzer`, `p3/fusion.py:AlertFusion`.
- **P4 (`p4/TODO.md`)**: you show its snapshots and provide image intake. Class: `p4/disease.py:DiseaseClassifier`.
