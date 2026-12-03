# Report deliverables: where each rubric item lives

Minimal implementations for the items the report rubric asks for. Each row says where the code is and how to
reproduce the numbers. Diagrams: [architecture.md](architecture.md).

| Rubric item | Where | How to run / evidence |
|---|---|---|
| Data flow + component design | `docs/architecture.md` sections 2-3 | Mermaid diagrams |
| Sequence / workflow | `docs/architecture.md` sections 4-5 | Mermaid diagrams |
| REST + server-side design | `api/server.py` | `make api` then http://localhost:8000/docs |
| Model deployment | `Dockerfile`, `docker-compose.yml` | `docker compose up --build` (UI :8501, API :8000) |
| Testing: n-fold | `p3/autotune.py` `cross_validate` | `make autotune`: 5-fold GroupKFold by clip |
| AutoML | `p3/autotune.py` `search` | random search over 8 behavior thresholds |
| HPC | `p3/autotune.py` `evaluate_all` | process pool over CPU cores; 1-core vs N-core timing in the report |
| Interpretability | `p3/autotune.py` `permutation_importance`; per-alert `evidence` | importance table; every finding stores feature values next to thresholds |
| Active learning / feedback loop | `p1/app.py` 👍/👎, `POST /feedback`, `p3/feedback.py` | answers → `data/feedback/feedback.jsonl` → `make feedback-retune` |

## REST API

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/health` | | status, which real stages load |
| GET | `/clips` | | sample clip ids |
| POST | `/analyze` | multipart `file` (video) **or** form `clip=seed:<id>`; optional `stages` (`mock` or comma list) | `report` + `recommendations` |
| POST | `/recommend` | a report JSON | steps + products |
| POST | `/feedback` | `{"clip_id", "alert_index", "correct"}` | the stored feedback row |

```bash
curl -X POST localhost:8000/analyze -F file=@my_tank.mp4
curl -X POST localhost:8000/analyze -F clip=seed:ich_white_spots
curl -X POST localhost:8000/feedback -H 'content-type: application/json' \
     -d '{"clip_id":"ich_white_spots","alert_index":0,"correct":true}'
```

Server-side design: stateless except for a small in-memory cache of the last report per clip (so `/feedback` can
attach the rule features). Uploads go to a temp dir that is deleted after analysis. It calls the same
`p1.runner` + `recommender` code as the UI, so the two never disagree.

## Deployment

One image, two entry points (`Dockerfile`). `docker-compose.yml` runs both and mounts `p4/weights` (the trained
model is gitignored) and `data/feedback` (so feedback survives restarts). Verified locally: the API container ran
the full real pipeline on `seed:fin_damage`; the UI container answered its health check.

Cloud: the same image runs on any container host. `deploy/entrypoint.sh` picks the service from `SERVICE`
(`ui` default, `api`) and listens on `$PORT` (set by Cloud Run, App Runner, Render, Fly), so nothing is hard-coded.

```bash
docker buildx build --platform linux/amd64 -t aquawatch .                 # amd64 for the cloud (Apple Silicon builds arm64 by default)
docker run -e PORT=8080 -p 8080:8080 aquawatch                            # UI
docker run -e SERVICE=api -e PORT=8090 -p 8090:8090 aquawatch             # API
PROJECT=<gcp-project> REGION=us-central1 sh deploy/cloudrun.sh            # both services on Cloud Run
```

Verified locally on 2026-11-30 with the amd64 image: both containers healthy on custom ports; `POST /analyze` on
`seed:ich_white_spots` returned `white_spots` and the Ick products with all four real stages loaded.

Real clips on the hosted site: `sh deploy/stage.sh build/space` assembles a build folder with the 10 FHA-MTT and 6 Mixkit
clips (38 MB, from `resources/videos/*/clips`) plus the model if present, with a `.dockerignore` that lets them in. Build or
push that folder instead of the repo root. Verified: the amd64 image listed 26 samples (10 seed + 16 real) and analyzed
`real:mixkit_10274`. FHA-MTT is CC BY 4.0 (credit is shown in the sample tab). Mixkit clips may be used in a project but not
redistributed on their own, so use a **private** repo/Space for them, or `--no-mixkit` for a public one.

Settings used on Cloud Run: 2 GiB / 2 vCPU, timeout 300 s, max 1 instance (the API keeps the last report per clip in
memory and the feedback file is local, so one instance keeps both consistent), upload limit 30 MB (Cloud Run HTTP/1
caps request bodies at 32 MB). Without `p4/weights/model.joblib` the disease stage falls back to the baseline
classifier; copy the file in before building to bake the trained model in. Feedback is lost when the instance
restarts (fine for a demo). The service is public and has no auth; the product images are fetched on first use.

## AutoML, k-fold CV, HPC, interpretability (`make autotune`)

The behavior stage is a rule model whose hyperparameters are the thresholds in `p3/thresholds.py`.

- **Data**: 10 seed clips x 5 copies (1 clean + 4 with box jitter σ=0.004 and 10% dropped boxes) = 50 samples.
- **Metric**: micro-F1 over (sample, behavior label); false-alarm rate on healthy samples.
- **k-fold**: 5 folds grouped by clip, so copies of one clip are never in both train and test.
- **AutoML**: random search (300 candidates from an 8-parameter grid), objective = F1 - 0.5 x false-alarm rate.
  Ties keep the shipped values.
- **HPC**: candidates are evaluated in chunks on a `ProcessPoolExecutor`.
- **Interpretability**: permutation importance, i.e. shuffle one feature across all tracks and measure the F1 drop.

Results (2026-11-30, 10-core laptop; full table in `data/p3/autotune.md` after a run):

| thresholds | 5-fold F1 | precision | recall | false-alarm rate |
|---|---|---|---|---|
| shipped | 0.939 ± 0.097 | 1.000 | 0.900 ± 0.155 | 0.000 |
| tuned per fold | 1.000 ± 0.000 | 1.000 | 1.000 | 0.000 |

- HPC: 2000 candidates, 1 core 2.98 s vs 9 cores 0.69 s, a **4.3x** speed-up.
- Most important features: `median_speed` (F1 drop 0.40), `p90_speed` (0.23), `mean_nn_distance` (0.17),
  `frac_bottom` (0.15), `frac_top` (0.14).
- **Why the tuned values are not shipped**: the seed clips are synthetic. The tuner lowers
  `ERRATIC_TURN_PER_STEP` to 1.2, which recovers the seed erratic fish, but P3-10 found that value raises false alarms
  on the real healthy Mixkit clips (see `p3/CALIBRATION.md`, "Known trade-off"). Real labeled clips are needed before
  tuned values replace the hand-calibrated ones.

## Feedback loop (active learning)

1. Each finding card in the UI asks **"Is this right? 👍 / 👎"** (or `POST /feedback`).
2. The answer is stored with the alert's rule features in `data/feedback/feedback.jsonl` (`p1/feedback.py`).
3. `make feedback-retune` (`p3/feedback.py`) searches thresholds that maximize seed F1 plus agreement with users,
   and writes `data/p3/suggested_thresholds.json`. A person reviews it before changing `p3/thresholds.py`.

Demo round (2026-11-30): 4 FHA-MTT top-down clips, all 16 lethargy alerts marked 👎 (fish resting along the tub wall,
see `p3/CALIBRATION.md`). Re-tuning moved `LETHARGY_ABS` 0.015 → 0.008 (plus small changes to `SLOW`, `SLOW_P90`,
`LETHARGY_REL`, `BOTTOM_FRACTION`). Agreement with users went from 0.00 to 0.38, so 6 of 16 false alerts were removed,
and seed F1 stayed at 1.000. A single 👎 on the seed `mixed_sick_fish` lethargy (a true positive) moved nothing:
the seed benchmark guards against wrong feedback.

Behavior answers are used by P3; visual answers (white spots, fin damage, fungus) are stored for P4 to add to
training data.

## Design patterns used

| Pattern | Where |
|---|---|
| Strategy / plug-in | `core/registry.py` swaps mock and real stages behind one interface |
| Factory | `core.registry.make(stage, real=...)` |
| Pipeline / chain | `core/orchestrator.py`: perception → behavior + disease → fusion |
| Facade | `p1/runner.py` hides the pipeline from UI, CLI and API |
| Mock object | `core/mocks.py` for parallel development and tests |
| Template method / interface | `core/interfaces.py` abstract stages |
| Null object | stages return empty results and never raise |
