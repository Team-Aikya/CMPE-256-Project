# AquaWatch demo script and report assets (owner: P1)

Goal: show that an aquarium video goes in and fish health alerts come out, and be honest about what the prototype cannot do.
Length: about 3 minutes. Setup (once): `make setup`, then `streamlit run p1/app.py`. Videos live in `resources/videos/` (Drive: `fha_clips.zip`, `mixkit_clips.zip`).

## Before you start
1. `make test-all` is green on `develop`.
2. `REAL=all make eval` and `make eval` were both run, so `data/scorecard.md` has the mode comparison.
3. Pre-render the clips below with the CLI so a slow machine never blocks the demo:
   `python -m p1.cli analyze seed:mixed_sick_fish --real all --out data/out/demo_mixed`
   `python -m p1.cli analyze real:mixkit_17950 --real all --out data/out/demo_healthy`
   `python -m p1.cli analyze real:mixkit_4021 --real all --out data/out/demo_limits`

## Script (3 minutes)
| Time | Show | Say |
|---|---|---|
| 0:00 | Slide or README: pipeline diagram (see figures) | "AquaWatch watches an aquarium video and flags common problems. It is a screening aid, not a diagnosis. Four stages: find and track fish, check behavior, check visible disease signs, fuse into alerts." |
| 0:30 | UI, all toggles off (mocks), clip `seed: mixed_sick_fish`, Analyze | "First on a synthetic clip with known problems, so we can check the answer. It reports lethargy and white spots, which is exactly what we planted." |
| 1:15 | Switch all four stages to real, analyze `real: mixkit_17950` (healthy lionfish) | "Now our real models on a real healthy tank. No alert: the system does not cry wolf here." |
| 1:45 | Analyze `real: mixkit_4021` | "Here it raises bottom sitting and surface gasping on fish that are fine. Our healthy-tank test shows this kind of false alarm, so we say it plainly." |
| 2:15 | Open `data/scorecard.md`, "By mode" table | "On 10 labeled synthetic clips real stages score F1 0.95; on 6 healthy real clips 3 are clean. Real data is where the work remains." |
| 2:40 | Limits (see below) | "No webcam, no live mode, a few common issues only, and our footage has no vet-confirmed labels." |

## What to say about limits (be explicit)
- Tested on synthetic clips plus 16 real clips. Only 6 real clips have labels, and those say "healthy" (checked by eye, not by a vet).
- The 10 FHA-MTT clips are top-down views of a tub, so surface gasping and bottom sitting are switched off for them. `lethargy` fires on all 10 and is unvalidated (resting carp look like lethargy).
- Disease classifier trained on public images (`p4/DATASET.md`). It is a screening hint.
- Tracker limits: `p2/LIMITS.md`. Classifier limits: `p4/LIMITS.md`. Behavior calibration: `p3/CALIBRATION.md`.

## Fallback if a real stage fails live
Real stages never crash the run (errors appear in the report), but they can be slow or wrong. If that happens: in the UI turn every toggle off (all mocks) and analyze `seed: mixed_sick_fish`, or play the pre-rendered `data/out/demo_*/annotated.mp4`. Say "this is the mock pipeline" out loud; do not present mock output as real results.

## Figures for the final report
1. **Pipeline diagram:** video -> perception (P2) -> behavior (P3) + disease (P4) -> fusion (P3) -> report/UI. Contracts: `core/schemas.py`.
2. **Scorecard table:** from `data/scorecard.md` (seed per-label P/R/F1, "By mode" table, healthy real clips).
3. **Three annotated frames:** a critical alert (`seed:surface_gasping`), a healthy clip with no alerts (`real:mixkit_17950`), a mixed case (`seed:mixed_sick_fish`). Grab them from `data/out/*/annotated.mp4`.
4. **Failure cases:** `real:mixkit_4021` false alarms; FHA-MTT `lethargy` on resting fish; tracker splitting one fish into several tracks (`p2/LIMITS.md`); classifier false positives (`p4/LIMITS.md`).
5. **Speed:** per-stage "video seconds per wall second" line from the scorecard.
6. **Dataset table:** `resources/SOURCES.md` sections A, B, D.

## Dry run checklist (from a clean clone)
- [ ] `make setup && make test-all` green
- [ ] unzip the Drive clips into `resources/videos/`
- [ ] `streamlit run p1/app.py` opens, mocks analyze `seed: mixed_sick_fish`
- [ ] `REAL=all` analysis of `real: mixkit_17950` finishes in under a minute
