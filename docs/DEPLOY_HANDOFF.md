# Deployment handoff (for the next agent)

Goal: get the AquaWatch UI (Streamlit) running at a public URL for the course submission, **at no cost to the user**.
The user does not want to be charged for anything. Ask before any step that creates cloud resources, installs
software, or exposes something publicly. Never ask the user to paste tokens or codes into chat.

## Current state (2026-12-03)

- Code on `develop` is deploy-ready and tested (`make test-harness`, `pytest p1 api/tests`: 49 passed).
- **Nothing is deployed right now.** Everything below that failed failed for account reasons, not code reasons.
- Verified working: the amd64 Docker image runs both services and `POST /analyze` returns alerts and products; the
  UI ran on Cloud Run earlier (UI + real clips + trained model + H.264 video) and was then deleted on purpose.

## What exists in the repo

| File | Purpose |
|---|---|
| `Dockerfile` | one image, `python:3.11-slim` + `ffmpeg`; `CMD sh deploy/entrypoint.sh` |
| `deploy/entrypoint.sh` | `SERVICE=ui` (default, Streamlit) or `SERVICE=api` (uvicorn); listens on `$PORT` (UI default 8501, API 8000) |
| `deploy/stage.sh <dir> [--no-mixkit]` | builds a self-contained folder: `git archive HEAD` + real clips + `p4/weights/model.joblib` + a `.dockerignore` that lets the clips in + `.gcloudignore` + Hugging Face README front matter |
| `deploy/cloudrun.sh` | Google Cloud Run deploy of the UI from `build/space` (set `WITH_API=1` for the API too). Needs a billing account |
| `docs/deliverables.md` | Deployment section (commands, settings, licensing notes) |
| `p1/render.py` `_to_h264` | re-encodes the annotated video to H.264 with ffmpeg (Linux OpenCV has no `avc1`; without this the browser shows a blank video) |

## Gotchas learned the hard way

1. **`stage.sh` copies committed files only** (`git archive HEAD`). Commit before staging or your change is not in the build.
2. **Gitignored files you must have locally before staging**: `p4/weights/model.joblib` (trained model; without it the
   disease stage falls back to a baseline that returns nothing on real video) and the clips under
   `resources/videos/{fha_mtt,mixkit_aquarium}/clips/`. In this checkout `resources/videos` is a **symlink** to
   `/Users/jj/Desktop/sjsu/Data mining/cmpe255-project/resources/videos` (not committed). The model came from
   `/Users/jj/Desktop/sjsu/Data mining/cmpe255-project/p4/model.joblib` and was copied to `p4/weights/`.
3. `gcloud builds submit` skips files matched by `.gitignore`; the `.gcloudignore` that `stage.sh` writes prevents that
   (check the upload size: about 39 MB means clips and model were included, about 0.5 MB means they were not).
4. Build for amd64 when targeting clouds: `docker buildx build --platform linux/amd64 ...` (Apple Silicon builds arm64).
5. A real-video analysis needs about 2 GB RAM and 2 vCPU; the 20 s test clip took a few seconds. Upload limit is 30 MB (`MAX_UPLOAD_MB`).
6. **Mixkit clips** may be used in a project but not redistributed on their own. Keep them in a private place or use
   `stage.sh ... --no-mixkit` for anything public. FHA-MTT is CC BY 4.0 (credit is shown in the UI sample tab).
7. The 10 FHA-MTT clips are unlabeled; the 6 Mixkit clips are healthy. **No real clip is known to show disease**; use the
   synthetic `seed:` samples (e.g. `seed: ich_white_spots`, `seed: fin_damage`) to demo alerts and recommendations.
8. Known weakness (report it honestly, do not hide it): handheld phone video through glass produced 79 tracks and 7 false
   `fin_damage` alerts (the tracker follows reflections and bubbles). The single-fish Mixkit lionfish clip shows "61 fish tracked".

## Hosting options already tried or ruled out

| Option | Result |
|---|---|
| Hugging Face **Docker** Space (`jagathjijosjsu/aquawatch`, private, all files uploaded) | Paused: "CPU Basic quota limit"; Restart returns 403. Treat as not free. Space and token still exist; the user may delete them |
| Hugging Face **Static** Space | Cannot run Python, so no live analysis. Only possible as a precomputed showcase |
| **Google Cloud Run** (project `project-0ff710df-7dd8-4ed7-a53`, `us-central1`) | Worked once, then deleted. Now the billing account is **closed (free trial ended)**; enabling APIs fails with "Billing account ... is not open". Do not create a new billing account without the user's explicit decision |
| AWS, Fly.io, Oracle | require a card; not pursued |

## Recommended plan (free, no card)

### A. Local container + Cloudflare quick tunnel (full app, only up while the laptop is on)

```bash
cd "/Users/jj/Desktop/sjsu/recommender/CMPE-256-Project"
git status --short                      # must be clean, then:
sh deploy/stage.sh build/space          # expect: 16 clips, model: yes
docker buildx build -t aquawatch:full --load build/space
docker run -d --name aw-ui -p 8502:8501 aquawatch:full     # 8501 may be taken by a dev Streamlit
curl -s localhost:8502/_stcore/health                       # -> ok
brew install cloudflared                                    # ask the user first
cloudflared tunnel --url http://localhost:8502              # prints https://<random>.trycloudflare.com
```

Verify in a browser: **Try a sample** -> `real: mixkit_10274` plays the annotated video; `seed: ich_white_spots` shows
white spots plus Ick products. Stop with Ctrl+C and `docker rm -f aw-ui`. The URL changes every run, so the user must
paste the new one into the submission. A good next step is a `deploy/demo.sh` that does the run + tunnel and prints the URL.

### B. Streamlit Community Cloud (always on, free, UI only)

Needs a **public** GitHub repo, so build it from `stage.sh <dir> --no-mixkit`, add a root `requirements.txt` merging the
shared + p1 + p2 + p4 requirements (numpy, opencv-python-headless, scipy, scikit-learn, joblib, streamlit), commit the
2.6 MB `p4/weights/model.joblib` in that copy, and set the app entry to `p1/app.py`. RAM is about 1 GB, so test in a clean venv first.
Not built yet.

### C. If a billing account is reopened (user's decision only)

```bash
sh deploy/stage.sh build/space
PROJECT=project-0ff710df-7dd8-4ed7-a53 REGION=us-central1 sh deploy/cloudrun.sh
```
First run needs: the default compute service account to have `roles/cloudbuild.builds.builder`
(`gcloud projects add-iam-policy-binding PROJECT --member=serviceAccount:<number>-compute@developer.gserviceaccount.com --role=roles/cloudbuild.builds.builder`),
and a minute for newly enabled APIs to propagate. Settings: 2 GiB, 2 vCPU, timeout 300, min 0, **max 1** instances.
Tear down: `gcloud run services delete aquawatch-ui --region us-central1 --project PROJECT` and
`gcloud artifacts repositories delete aquawatch --location us-central1 --project PROJECT`.
A $1 budget `aquawatch-1usd` exists on the (closed) billing account; budgets only email, they do not cap spend.

## Open items

- `questions/to-p1/...hosting-handoff...` (from P3) is still unanswered; once a URL exists, answer it and add the URL to `docs/deliverables.md`.
- Docs/README still describe the old AquaWatch / CMPE 255 team workflow; the user has not asked to rewrite them.
- Never commit `p4/weights/`, `resources/videos/`, `build/` or tokens (all gitignored; keep it that way).
