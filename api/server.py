"""AquaWatch REST API (server side). Thin layer over the same code the Streamlit UI uses.

    uvicorn api.server:app --port 8000        # docs at http://localhost:8000/docs

GET  /health                  liveness + which real stages load
GET  /clips                   sample clips that can be analyzed
POST /analyze                 multipart `file` (video) or form `clip` ("seed:<id>" / "real:<id>"); optional `stages`
POST /recommend               body = a report JSON (as returned by /analyze) -> steps + products
POST /feedback                {"clip_id", "alert_index", "correct"} on the last analysis of that clip
"""
from __future__ import annotations

import os
import shutil
import tempfile
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from core.registry import STAGES
from core.schemas import Report
from p1 import feedback, runner
from recommender import recommend

app = FastAPI(title="AquaWatch API", version="1.0",
              description="Analyze an aquarium video for fish behavior and visible disease signs, "
                          "and get first steps and product recommendations.")
_LAST: dict[str, Report] = {}  # clip_id -> last report (for /feedback); in-memory, per process
_MAX_KEEP = 100


def _stages(spec: Optional[str]) -> set[str]:
    avail = {s for s, err in runner.real_available().items() if err is None}
    if not spec:
        return avail
    if spec.strip().lower() == "mock":
        return set()
    want = {s.strip() for s in spec.split(",") if s.strip()}
    bad = want - set(STAGES)
    if bad:
        raise HTTPException(422, f"unknown stages {sorted(bad)}; choose from {list(STAGES)} or 'mock'")
    return want & avail


@app.get("/health")
def health():
    return {"status": "ok", "real_stages": {s: err is None for s, err in runner.real_available().items()}}


@app.get("/clips")
def clips():
    return {"clips": list(runner.available_clips().values())}


@app.post("/analyze")
async def analyze(file: Optional[UploadFile] = File(None), clip: Optional[str] = Form(None),
                  stages: Optional[str] = Form(None, description="comma list of real stages, or 'mock'")):
    if not file and not clip:
        raise HTTPException(422, "send a video as `file` or a sample id as `clip`")
    tmpdir = None
    try:
        if file:
            tmpdir = tempfile.mkdtemp(prefix="aquawatch_api_")
            spec = os.path.join(tmpdir, os.path.basename(file.filename or "upload.mp4"))
            with open(spec, "wb") as fh:
                shutil.copyfileobj(file.file, fh)
        else:
            spec = clip
        try:
            c = runner.resolve_clip(spec)
        except ValueError as e:
            raise HTTPException(400, str(e))
        report, _ = runner.analyze(c, _stages(stages))
    finally:
        if tmpdir:
            shutil.rmtree(tmpdir, ignore_errors=True)
    if len(_LAST) >= _MAX_KEEP:
        _LAST.pop(next(iter(_LAST)))
    _LAST[report.clip_id] = report
    return {"report": report.to_dict(), "recommendations": recommend(report).to_dict()}


@app.post("/recommend")
def recommend_endpoint(report: dict):
    try:
        r = Report.from_dict(report)
    except Exception as e:  # malformed report JSON
        raise HTTPException(422, f"invalid report: {e}")
    return recommend(r).to_dict()


class FeedbackIn(BaseModel):
    clip_id: str
    alert_index: int
    correct: bool


@app.post("/feedback")
def post_feedback(body: FeedbackIn):
    report = _LAST.get(body.clip_id)
    if report is None:
        raise HTTPException(404, f"no recent analysis for clip {body.clip_id!r}; call /analyze first")
    if not 0 <= body.alert_index < len(report.alerts):
        raise HTTPException(422, f"alert_index must be 0..{len(report.alerts) - 1}")
    return {"saved": feedback.record(report, body.alert_index, body.correct, source="api")}
