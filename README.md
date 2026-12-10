# AquaWatch: aquarium fish health screening, with a recommender (CMPE 256)

**[Read the full project report (PDF)](docs/report/AquaWatch_Project_Report.pdf)**

Upload a video of an aquarium and AquaWatch tracks the fish, flags signs of stress or disease, and then tells you
what to do about it: first steps plus product suggestions with store links.

- **Behavior signs** (from how the fish move): `surface_gasping`, `bottom_sitting`, `lethargy`, `erratic_swimming`, `isolation`
- **Visible signs** (from fish close-ups): `white_spots` (possible ich), `fin_damage` (possible fin rot), `fungus_patch`
- **Output:** a plain-English verdict, ranked alerts with timestamps, an annotated video, close-up snapshots, and a
  "What you can do" section with products.

It is a screening aid, not a veterinary diagnosis. Everything runs offline on a laptop CPU: no GPU, no API keys, no LLM.

**Course submission:** [paper](docs/paper/AquaWatch_Paper.pdf) ·
[slide deck](docs/presentation/AquaWatch_Deck.pptx) · [presentation script](docs/presentation_script.pdf) ·
[CRISP-DM](docs/methodology/CRISP-DM.md) · [metrics and figures](docs/metrics/README.md) ·
[rubric to file map](docs/SUBMISSION.md) · [retraining guide](docs/RETRAIN.md)

> The full project report (rubric write-up, measurements, limitations) is in
> [`docs/report/AquaWatch_Project_Report.pdf`](docs/report/AquaWatch_Project_Report.pdf). It was written for the
> original CMPE 255 version of the project; this repository adds the recommender, REST API, Docker and deployment tooling.

## How it works

```
video -> Perception (P2) -> Behavior (P3) ----+
         detect + track     5 motion rules     +-> Alert Fusion (P3) -> Report -> Recommender -> UI / CLI / API
                         -> Disease (P4) ------+    merge, rank,        (alerts)   steps + products
                            fish crops + model      escalate
```

| Stage | Folder | What it does |
|---|---|---|
| Platform, UI, evaluation | `core/`, `p1/` | locked data contracts, orchestrator, renderer, CLI, Streamlit UI, scorecard |
| Perception | `p2/` | color/contrast fish detection, Hungarian multi-object tracking |
| Behavior + fusion | `p3/` | motion features, 5 calibrated rules, alert merging and escalation |
| Disease | `p4/` | 790-feature fish-crop classifier (HistGradientBoosting), baseline fallback |
| Recommender | `recommender/` | maps alerts to first steps and products (this repo's addition) |
| REST API | `api/` | FastAPI wrapper: `/analyze`, `/recommend`, `/feedback` |

Stages never import each other. They talk only through the typed contracts in `core/schemas.py`, so each can be
mocked or real (`REAL=...`). See [`docs/architecture.md`](docs/architecture.md) and [`COMMON.md`](COMMON.md).

## Results (from the report)

| Measure | Value |
|---|---|
| Visual classifier, held-out test (279 unique fish) | 86.7% top-1, 0.794 macro-F1 (baseline 0.164) |
| End-to-end on 10 synthetic seed clips (`REAL=all`) | micro-F1 0.947 |
| Healthy real clips (6 Mixkit tanks) | visual false alarms 28 to 0; behavior false alarms 399 to 1 |
| Speed on a laptop CPU | 4.7x to 22x faster than real time |
| Automated tests | 115 passing at report time |

Known limits: there is no labeled sick real video, so real-video recall is unproven; the detector can box reflections,
bubbles and plants on handheld or cluttered footage (false alarms); striped or spiny species can mimic disease.
Details in [`p2/LIMITS.md`](p2/LIMITS.md), [`p4/LIMITS.md`](p4/LIMITS.md) and the report.

## Run it

You need Python 3.11 or newer and `make`. Docker is optional.

### 1. Set up

```bash
git clone git@github.com:Team-Aikya/CMPE-256-Project.git
cd CMPE-256-Project
make setup                 # creates .venv and installs everything
make test-harness          # quick check that the install works
```

### 2. Get the model (needed for real-video disease detection)

The trained model `model.joblib` (2.5 MB) is not in git. Download it from the team Drive (link in
[`p4/weights.md`](p4/weights.md)) and put it at `p4/weights/model.joblib`. Without it, synthetic samples still work,
but real videos get no disease alerts.

### 3. Start the web app

```bash
.venv/bin/streamlit run p1/app.py
```

Open http://localhost:8501. Use **Try a sample** (start with `seed: ich_white_spots`) or **Upload a video**
(MP4, MOV, AVI or MKV; a steady 10 to 60 second clip works best). Technical details are under **Settings** (sidebar)
and **Technical details**.

### 4. Or use the command line

```bash
.venv/bin/python -m p1.cli list                              # available samples
.venv/bin/python -m p1.cli analyze seed:ich_white_spots      # alerts + what to do
REAL=all .venv/bin/python -m p1.cli analyze path/to/my_tank.mp4 --out out/   # your own video, real stages
```

Outputs go to `data/out/<clip>/` (or `--out`): `report.json`, `recommendations.json`, `annotated.mp4`, `snapshots/`.
Add `--no-advice` to hide the recommendation text.

### 5. Or the REST API

```bash
make api                                                     # http://localhost:8000/docs
curl -X POST localhost:8000/analyze -F clip=seed:ich_white_spots
curl -X POST localhost:8000/analyze -F file=@my_tank.mp4
```

Endpoints: `GET /health`, `GET /clips`, `POST /analyze`, `POST /recommend`, `POST /feedback`.

### 6. Or Docker

```bash
docker compose up --build        # UI http://localhost:8501, API http://localhost:8000/docs
```

One image, two services: set `SERVICE=ui` (default) or `SERVICE=api`; it listens on `$PORT`.

## Real sample clips (optional)

Real clips are not in git (size and licensing). Without them only the 10 synthetic `seed:` samples appear. To add them:
get `fha_clips.zip` and the Mixkit zip from the team Drive (see [`resources/SOURCES.md`](resources/SOURCES.md)), unzip
into `resources/videos/`, and they appear as `real:` samples. Credits: FHA-MTT carp clips, Wang Bo 2025, CC BY 4.0
([Zenodo 17518455](https://zenodo.org/records/17518455)); Mixkit stock clips, Mixkit License. None of the real clips
is known to show disease: use the `seed:` samples to demo alerts.

## Testing and evaluation

```bash
make test-harness                 # shared contracts and recommender
STRICT=1 make test-p1             # one member's tests (p1, p2, p3, p4)
make test-integration MEMBER=p1   # real stages through the full pipeline
make test-all                     # everything
make test-api                     # REST API + autotune tests
make eval                         # scorecard -> data/scorecard.md and .json (REAL=all for real stages)
make autotune                     # 5-fold CV + random-search threshold tuning + HPC timing (P3)
```

## Metrics, ablations and dashboards

```bash
make ablations      # 32 ablation runs over the real pipeline -> data/ablations.json
make metrics        # regenerate docs/metrics/figures/*.png (13 figures when test predictions exist)
make tensorboard    # logs to runs/aquawatch and serves http://localhost:6006
make retrain-prep   # check datasets before retraining (see docs/RETRAIN.md)
```

The web app has a **Model & metrics** tab (inputs/outputs, key metrics, why each parameter was chosen, results).
Classifier numbers are *recorded* from the P4 training run; ablation and tuning numbers are *measured* here.
Confusion matrix, ROC and PR curves need the disease datasets: run `make p4-curves` after `make retrain`.
CI (`.github/workflows/ci.yml`) runs tests and a Docker smoke test; `pipeline.yml` is the manual/weekly
production pipeline (tests, eval, autotune, ablations, figures, TensorBoard logs).

## Recommender: what to do about the fish

After the analysis, `recommender/` turns the alerts into first steps and product suggestions with store links.

- `python -m p1.cli analyze seed:ich_white_spots` prints the steps and products; `recommendations.json` is written next to `report.json`.
- The UI shows a "What you can do" section with numbered first steps and product cards (image, "View product" and "Search Amazon / Chewy" buttons).
- How it ranks: each catalog product (`recommender/catalog.json`) says how strongly it helps each issue label (0 to 1). An issue's weight is its strongest alert (severity x confidence); a product's score is the sum of weight x strength. The list is capped at 6 with at most 2 per category.
- Links: every product has a checked product page and image, plus Amazon and Chewy search links as a fallback if a page moves. Images are downloaded once and cached in `data/product_images/`; set `AQUAWATCH_OFFLINE=1` to disable network use (placeholders are shown).
- To add or change products, edit the catalog; `make test-harness` validates it.
- Advice is a screening aid, not veterinary guidance (see the disclaimer in the catalog).

## Deploying

See [`docs/DEPLOY_HANDOFF.md`](docs/DEPLOY_HANDOFF.md) (current status, free options, exact commands) and the
Deployment section of [`docs/deliverables.md`](docs/deliverables.md).

## Repository map

```
core/        locked contracts, registry, orchestrator, video I/O, synthetic clips
p1/          runner, renderer, CLI, Streamlit app, feedback
p2/ p3/ p4/  perception, behavior + fusion, disease classifier
recommender/ catalog.json, engine.py, images.py
api/         FastAPI service
deploy/      entrypoint, staging and Cloud Run scripts
docs/        architecture, deliverables, demo script, deploy handoff, report/
resources/   data sources, benchmark manifest (videos and datasets are not in git)
questions/   team question mailbox
tests/ scripts/
```

## Team

Team Aikya: P1 platform, UI and evaluation; P2 perception; P3 behavior and alert fusion; P4 disease classifier.
Ownership rules and git workflow are in [`COMMON.md`](COMMON.md).

## Data and licenses

Disease images come from six public datasets (CC BY 4.0 or similar) listed with their licenses in
[`resources/SOURCES.md`](resources/SOURCES.md). The raw datasets and videos are not redistributed here.
