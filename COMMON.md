# COMMON.md: single source of truth

If anything anywhere disagrees with this file, this file wins. Owner: P1 (changes via question to P1).

## 1. What we are building

**AquaWatch**: a prototype that watches an aquarium and warns about common fish health problems.
Input for this project is an **aquarium video file** (a live webcam is future work and out of scope).
Output is a ranked list of alerts with timestamps and evidence, plus an annotated video.

We deliberately do NOT detect every disease. We cover a small, common set (`core/labels.py`):

| kind | labels |
|---|---|
| behavior | `surface_gasping`, `bottom_sitting`, `lethargy`, `erratic_swimming`, `isolation` |
| visual | `white_spots` (ich), `fin_damage` (fin rot), `fungus_patch` |

## 2. What we all have to achieve in common

1. A working demo: pick a video, get annotated video + alerts, in one command or one UI page.
2. All four slices plug into the shared pipeline through the registry, with `make test-all` green.
3. A measured scorecard (`make eval`) on the seed benchmark and on real clips, with honest limitations.
4. Everything reproducible from a clean clone: `make setup`, `make test-harness`.

Language/stack: **Python 3.11+** (3.11 to 3.13 recommended), OpenCV, numpy, pytest. **No LLM anywhere** (no API keys, no `.env`). Alert text is rule-based templates.

## 3. Architecture

```
video file
   |  core.video (P1)  -> Clip
   v
[perception  P2]  Clip -> TrackSet            (boxes + stable track ids)
   |            \
   v             v
[behavior P3]   [disease P4]                  (both read Clip + TrackSet, emit Finding lists)
   \             /
    v           v
[fusion P3]  Clip + TrackSet + all Findings -> Report (ranked Alerts)
   |
   v
P1: CLI, annotated video, UI, eval scorecard      (all driven by core.orchestrator.Pipeline)
```

## 4. Members, ownership, and the ONE-owner rule

| member | folder | owns |
|---|---|---|
| **P1** Platform | `p1/` | shared skeleton, harness, ingest, annotated video, CLI, UI, eval/metrics, integration, demo |
| **P2** Perception | `p2/` | fish detection + tracking |
| **P3** Behavior and fusion | `p3/` | behavior rules, alert fusion (severity, confidence, ranking, message text) |
| **P4** Disease | `p4/` | visual disease classifier, its dataset prep and training |

Every path has exactly one owner:

| path | owner | notes |
|---|---|---|
| `COMMON.md`, `AGENTS.md`, `CLAUDE.md`, `.cursor/**` | P1 | |
| `core/**` | P1 | **LOCKED**, see section 6 |
| `tests/**`, `scripts/**`, `Makefile`, `pytest.ini`, `requirements.txt`, `.gitignore` | P1 | members never edit; send a `harness-bug` question |
| `resources/videos/**`, `resources/benchmark/**`, `resources/README.md`, `resources/SOURCES.md` (except section D rows) | P1 | agents of other members may read; see "Writing to resources/" below |
| `resources/disease_images/**` | P4 | |
| `resources/<any new subfolder>/**` | the member who created it | name it after the source id, and say who owns it in `resources/SOURCES.md` |
| `resources/SOURCES.md` section D rows | whoever downloaded that dataset | one row per dataset; append or edit only your own rows |
| `questions/README.md`, `docs/**` | P1 | `docs/demo.md` is the demo script |
| `questions/to-pN/*` | creator writes the file once; **only pN edits it afterwards** | |
| `p1/**` | P1 | |
| `p2/**` | P2 | includes `p2/requirements.txt`, `p2/tests/` |
| `p3/**` | P3 | |
| `p4/**` | P4 | |
| `data/**` | nobody commits | gitignored. Write only into your own subfolder: `data/p2/`, `data/p3/`, `data/p4/`; P4 also owns `data/snapshots/`; P1 owns `data/out/` and `data/scorecard.*` |

**Writing to `resources/`:** every member's agent MAY add files under `resources/`, with these limits:
1. Write only inside a subfolder you own (table above) or a **new** subfolder you create, named after the source id (e.g. `resources/disease_images/rf_fin_rot/`).
2. Never modify or delete a file someone else added. If another member's file is wrong, send them a question.
3. Record every dataset you add in `resources/SOURCES.md` section D (id, who, date, license, notes). Check the license first; do not add files whose license forbids reuse.
4. Heavy files (videos, archives, images in bulk, weights) are gitignored and shared via the team Drive; commit only light files (docs, small JSON/CSV).
5. Generated or derived output (splits, crops, features, snapshots) still goes to the gitignored `data/<your folder>/`, not `resources/`.

## 5. Resources: which file feeds which member

Candidate datasets are already researched in **`resources/SOURCES.md`** (license, size, how to download, verified vs unverified). Nobody needs to search for data again; follow section C there. Files are downloaded into `resources/` by humans or by the owning member's agent (rules in section 4, "Writing to `resources/`"); heavy ones are gitignored and shared via the team drive.

| resource | feeds | purpose | who downloads | status |
|---|---|---|---|---|
| `fha_mtt`: healthy and diseased crucian carp videos, CC BY 4.0, 7 GB (`resources/videos/fha_mtt/`) | P2, P3, P1 | tracking, behavior calibration, real-clip eval | **P1**: `python scripts/fetch_resources.py fetch fha_mtt` | not downloaded |
| Mixkit stock tank clips (`resources/videos/mixkit_aquarium/`) | P1, P3 | demo, false-alarm check on healthy tanks | **P1** (optional, manual) | 6 clips labeled healthy in `real_clips.json` (2026-11-29) |
| real clip labels (`resources/benchmark/real_clips.json`) | P1, P3 | ground truth for real clips | **P1** (P1-03) | TODO |
| Roboflow / Kaggle fish disease images (`resources/disease_images/<id>/`) | P4 | train/eval the visual classifier | **P4** (SOURCES.md section C) | not downloaded |
| `resources/SOURCES.md` | everyone | origin and license of every file | P1 keeps it current | researched 2026-11-13 |

Known gap: no public aquarium video is labelled with our behavior classes. See SOURCES.md for the plan (FHA-MTT plus synthetic seed clips, optionally one self-filmed tank).

Until real files arrive everyone works on the **seed benchmark** (`tests/fixtures/seed_clips.json`, 10 synthetic clips, rendered on demand by `core/synth.py`). Synthetic clips prove plumbing; they say nothing about real accuracy.

## 6. LOCKED shared contracts (`core/`, owner P1)

Read the code, it is the contract: `core/schemas.py`, `core/labels.py`, `core/interfaces.py`, `core/registry.py`.

- Coordinates are **normalized 0..1**, y grows downward (y=0 is the water surface). Time is **seconds**. Track id is an int unique within a clip.
- Data types: `Clip`, `Box`, `FishTrack`, `TrackSet`, `Finding`, `Alert`, `Report`.
- Stage interfaces and the **exact classes/files the registry imports** (constructors take **no arguments**; `run()` **never raises** on empty or odd input; no mutation of inputs):

| stage | class | file | signature |
|---|---|---|---|
| perception (P2) | `Perception` | `p2/perception.py` | `run(clip) -> TrackSet` |
| behavior (P3) | `BehaviorAnalyzer` | `p3/behavior.py` | `run(clip, tracks) -> list[Finding]` (kind `"behavior"` only) |
| disease (P4) | `DiseaseClassifier` | `p4/disease.py` | `run(clip, tracks) -> list[Finding]` (kind `"visual"` only) |
| fusion (P3) | `AlertFusion` | `p3/fusion.py` | `run(clip, tracks, findings) -> Report` (ranked: severity desc, then confidence desc) |

Each real class must subclass the matching base in `core/interfaces.py`.

- **Mocks** for every stage live in `core/mocks.py`. They are fixture-driven (they read the ground truth carried in `clip.meta`).
- **Registry**: `core.registry.Registry()` returns mock or real per stage. Select real stages with env `REAL=perception,behavior`, `REAL=p3`, or `REAL=all`. Nobody else imports `p1..p4` packages.
- **Shared helpers** (use them, do not rewrite): `core/video.py` (`clip_from_video`, `iter_frames`, `crop_box`, `save_image`), `core/orchestrator.py` (`Pipeline`), `core/fixtures.py`, `core/synth.py`.
- **Changing `core/`**: send a **SCHEMA-CHANGE** question to P1 (`python scripts/questions.py new --from pX --to p1 --type schema-change --title "..."`). Only **additive, optional** fields are allowed. For experiments use the free-form `meta` / `evidence` dicts, no approval needed.
- No LLM wrapper exists (decided: no LLM). Do not add one.

## 7. Decided boundaries (things that could overlap)

| question | decision |
|---|---|
| Who owns shared plumbing (schemas, registry, orchestrator, video IO, fixtures, mocks)? | **P1** |
| Who finds fish and assigns track ids? | **P2** only. Nobody else runs a detector or tracker. |
| Who reads motion and decides behavior? | **P3** (`BehaviorAnalyzer`). P2 does not compute speed/zone/behavior. |
| Who looks at fish pixels for disease? | **P4** (`DiseaseClassifier`) only. It crops with `core.video.crop_box`. |
| Who sets `Finding.confidence`? | The stage that produced the finding (P3 for behavior, P4 for visual). |
| Who sets `Alert.confidence`, severity, merging, dedupe, ranking, message text? | **P3 `AlertFusion`** only. `core.labels.DEFAULT_SEVERITY` is a mock default, not policy. |
| Who saves snapshot images? | **P4** for visual findings, into `data/snapshots/`. Behavior findings have no snapshot. |
| Who draws the annotated video? | **P1** (`p1/render.py`). |
| Who owns metrics, scorecard and the UI? | **P1** (`scripts/eval.py`, `p1/`). Members may add their own *internal* metric scripts under their folder (e.g. `p2/eval_tracking.py`), these do not replace the scorecard. |
| Who owns thresholds? | Each stage owns its own, in one documented file (`p3/thresholds.py`, `p4/config.py`, `p2/config.py`). |
| Who owns the benchmark and fixtures? | **P1**. If you need a new fixture case, ask. |
| Who prepares training data for P4? | **P4** (`p4/data_prep.py`), output only under `data/p4/`. |
| Who decides what the demo shows? | **P1**. |

## 8. Test commands (same for everyone, run from the repo root)

| command | meaning |
|---|---|
| `make setup` | create `.venv`, install shared deps and every `pN/requirements.txt`. Add your libraries **only** to your own `pN/requirements.txt`. |
| `make test-harness` | self-test of schemas, mocks, fixtures, registry, mailbox, docs. Run once after cloning. |
| `make test-pN` | shared contract tests against YOUR real class(es) plus your own `pN/tests/`. Skipped until your class exists. (`make test-p1` runs the harness plus `p1/tests`.) |
| `STRICT=1 make test-pN` | **handoff gate**: skips become failures, and `pN/tests/` must contain tests. |
| `make test-integration MEMBER=pN` | your REAL stages plus mocks for everyone else, driven by the real `Pipeline` over every seed clip. Proves your slice plugs in. |
| `make test-all` | all real modules together (STRICT implied). Run at integration merge. |
| `make eval` | runs the evaluation, writes `data/scorecard.md` and `.json`. `REAL=...` selects real stages. |
| `make fixtures` | P1 only: regenerate `tests/fixtures/seed_clips.json`. |
| `make questions MEMBER=pN` | list open questions addressed to you and to-all. |

Tests are offline, deterministic and never read `.env`. Members must not edit `tests/`. If a check is wrong, send a `harness-bug` question to P1.

**Done = `STRICT=1 make test-pN` AND `make test-integration MEMBER=pN` are both green.**

## 9. Rules for agents (obey exactly)

1. **Build ONLY what your `TODO.md` lists.** Never create or edit files outside your folder. Never build anything that appears in another member's TODO.
2. **Ownership**: every path has exactly one owner (section 4). If you need a change in a path you do not own, send a question.
3. **Conflict protocol when confused:**
   1. Re-read this file.
   2. Read the other members' `TODO.md` files. If the item is in someone else's list, do NOT build it; use the mock or interface instead.
   3. If it is in nobody's TODO, do NOT invent it. Send a question to the most plausible owner, keep going, and add no "nice to haves" until your TODO is fully checked.
4. **Never import another member's package** (`p1`..`p4`) directly. Cross-member calls go through `core` (registry, interfaces, schemas, mocks).
5. **Session start routine:** `git pull`, then `make questions MEMBER=pN`, and answer open questions addressed to you.
6. **Questions never block you.** Every question has a *Proposed answer* and a *Workaround*; continue with the workaround. Format and statuses: `questions/README.md`.
7. **Never edit** `core/`, `tests/`, `scripts/`, `Makefile`, or another member's folder or inbox files. `resources/` is writable under the limits in section 4 ("Writing to `resources/`"): only your own or a new subfolder, never change others' files.
8. `run()` never raises. Constructors take no arguments. Do not mutate inputs.
9. Tick the checkbox in your `TODO.md` only when the task's acceptance test passes.
10. Keep heavy files (weights, videos, datasets) out of git; they go in `data/` or `resources/` (gitignored for heavy types).

## 10. Git and timeline

- `main` is **protected**. Branches: `feature/pN-<short-topic>`. PR into `develop`; later `develop` into `main`. Always **merge commits, never squash**.
- Before a PR to `develop`: `STRICT=1 make test-pN` and `make test-integration MEMBER=pN` green.
- Commit only files inside your own folder.

| milestone | date | what happens |
|---|---|---|
| Kickoff | TBD | everyone clones, `make setup`, `make test-harness`, reads COMMON.md and own TODO.md |
| Independent build | TBD to TBD | each member builds their TODO against mocks |
| Integration freeze | TBD | merge all into `develop`, P1 runs `make test-all` and `make eval` |
| Testing and polish | TBD to TBD | fix integration issues, real-clip calibration, demo, report |
| Final delivery | TBD | demo and submission |

(P1: fill in the dates once the deadline is known.)
