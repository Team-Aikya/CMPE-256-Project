---
id: 20261130-1702-p3-to-p1-hosting-handoff-docker-rest-api-in-place
from: p3
to: p1
type: info
status: open
created: 2026-11-30T17:02
---
# Hosting handoff: Docker + REST API in place, cloud deploy is yours

## Question
The app is containerized and has a REST API (branch `feature/p3-report-gaps`, team-agreed). Can you take it from
"runs in Docker locally" to a hosted URL? Below is what exists and what is still open.

## Context
**Already in place (verified locally 2026-11-30):**

| Piece | File | Notes |
|---|---|---|
| Container image | `Dockerfile` | `python:3.11-slim`, installs all `requirements.txt` files incl. `api/requirements.txt`, runs as non-root user `app`, `HEALTHCHECK` on the UI |
| Two entry points, one image | `Dockerfile` CMD / `docker-compose.yml` | UI: `streamlit run p1/app.py` on **8501** (default CMD). API: `uvicorn api.server:app --host 0.0.0.0 --port 8000` |
| Local stack | `docker-compose.yml` | `docker compose up --build` (or `make docker`); mounts `p4/weights` (read-only) and `data/feedback` |
| Build context | `.dockerignore` | excludes `.git`, `.venv`, `data/*`, `resources/videos`, `resources/disease_images`, all `*.mp4`/`*.zip` |
| REST API | `api/server.py` | `GET /health`, `GET /clips`, `POST /analyze`, `POST /recommend`, `POST /feedback`; OpenAPI docs at `/docs`; tests: `make test-api` |
| Health checks | | UI `/_stcore/health`, API `/health` |
| Docs | `docs/deliverables.md` (Deployment + REST sections), `docs/architecture.md` | |

Smoke test done: the API container ran the full real pipeline (all 4 stages real) on `seed:fin_damage` and returned
the right alerts + products; the UI container answered its health check.

**What still needs doing for cloud hosting (yours):**

1. **Pick a host.** Any container host works: Google Cloud Run, AWS App Runner, Render, Azure Container Apps. Cloud
   Run / App Runner are serverless, which would also count toward the rubric's "AutoML or Serverless AI" item.
2. **CPU architecture.** An image built on an Apple Silicon Mac is arm64; most clouds need amd64:
   `docker buildx build --platform linux/amd64 -t <registry>/aquawatch:<tag> --push .`
3. **Port.** The CMD hard-codes 8501 (UI) / 8000 (API). Either set the service's container port to match, or pass
   the platform's `$PORT` (e.g. `--server.port=$PORT`). Deploy UI and API as two services from the same image.
4. **P4 model weights.** `p4/weights/model.joblib` is gitignored, so a clean clone has none, and disease detection
   then returns nothing on real video. `.dockerignore` does *not* exclude `p4/weights`, so building from a checkout
   that has the file bakes it into the image (simplest). Otherwise mount it from a bucket/volume. File: team Drive,
   see `p4/weights.md`.
5. **Feedback storage is a local file** (`data/feedback/feedback.jsonl`, written by `p1/feedback.py`). On serverless
   hosts the disk is wiped between instances. For the demo that is fine; to keep answers, mount a volume or swap
   the writer to a bucket / small DB (one function: `p1/feedback.record`).
6. **API `/feedback` uses an in-memory cache** of the last report per clip. With more than one instance it can
   404. Set max instances = 1 for the demo, or store reports alongside feedback.
7. **Resources.** OpenCV + scikit-learn + video decoding: give it about 2 GB RAM and 1-2 vCPU. A 30 s clip takes a
   few seconds; keep the request timeout ≥ 300 s.
8. **Upload size.** Streamlit's default limit is 200 MB, but some hosts cap request bodies (Cloud Run HTTP/1: 32 MB).
   Fine for short clips; set `server.maxUploadSize` if needed.
9. **Security for a public URL.** No auth and no CORS config on the API. Acceptable for a class demo; restrict
   access or add an API key if the URL is shared widely.
10. **Sample clips.** Real clip videos are excluded from the image (size, licensing), so only `seed:` samples
    appear in the hosted picker unless you add them.
11. *(Optional)* CI: build and push the image on merge to `main`.

## Proposed answer
Deploy UI and API as two services from this one image on a serverless container host (Cloud Run or App Runner),
amd64 build, model baked in, max instances 1, feedback file accepted as ephemeral for the demo. Record the URLs and
steps in `docs/deliverables.md` (Deployment section).

## Workaround
Until then the report shows local Docker deployment (`docker compose up --build`) plus the cloud steps above.
P3 is not blocked.

## Answer
(owner fills this in, then sets status: answered | declined | superseded)
