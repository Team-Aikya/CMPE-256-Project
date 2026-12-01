#!/bin/sh
# Deploy the UI and the API to Google Cloud Run from this one image.
#   PROJECT=my-gcp-project REGION=us-central1 sh deploy/cloudrun.sh
# Builds from build/space (run `sh deploy/stage.sh build/space` first: it adds the real clips and the model).
# Only the UI is deployed; set WITH_API=1 to also deploy the REST API.
# Needs: gcloud logged in, billing on, Cloud Build + Cloud Run + Artifact Registry APIs (enabled below).
# Put p4/weights/model.joblib in place first if you want the trained model baked in (otherwise the baseline runs).
set -e
PROJECT="${PROJECT:-$(gcloud config get-value project)}"
REGION="${REGION:-us-central1}"
IMAGE="$REGION-docker.pkg.dev/$PROJECT/aquawatch/aquawatch:$(git rev-parse --short HEAD 2>/dev/null || echo latest)"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project "$PROJECT"
gcloud artifacts repositories describe aquawatch --location "$REGION" --project "$PROJECT" >/dev/null 2>&1 ||
  gcloud artifacts repositories create aquawatch --repository-format docker --location "$REGION" --project "$PROJECT"
gcloud builds submit --tag "$IMAGE" --project "$PROJECT" "${SRC:-build/space}"   # builds amd64 in the cloud

COMMON="--image $IMAGE --region $REGION --project $PROJECT --memory 2Gi --cpu 2 --timeout 300 --min-instances 0 --max-instances 1 --allow-unauthenticated"
gcloud run deploy aquawatch-ui  $COMMON --set-env-vars SERVICE=ui
[ "$WITH_API" = 1 ] && gcloud run deploy aquawatch-api $COMMON --set-env-vars SERVICE=api || true
gcloud run services list --project "$PROJECT" --region "$REGION" --format 'table(metadata.name,status.url)'
