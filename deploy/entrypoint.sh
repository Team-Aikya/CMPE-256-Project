#!/bin/sh
# One image, two services. SERVICE=ui (default) or api. Honors $PORT (Cloud Run, App Runner, Render, Fly set it).
set -e
case "${SERVICE:-ui}" in
  ui)  exec streamlit run p1/app.py --server.address=0.0.0.0 --server.port="${PORT:-8501}" \
         --server.headless=true --server.maxUploadSize="${MAX_UPLOAD_MB:-30}" ;;
  api) exec uvicorn api.server:app --host 0.0.0.0 --port "${PORT:-8000}" ;;
  *)   echo "SERVICE must be ui or api" >&2; exit 2 ;;
esac
