"""REST API smoke tests (offline: seed clips, mock stages). Run: pytest api/tests"""
import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from api.server import app  # noqa: E402

client = TestClient(app)


def test_health_and_clips():
    assert client.get("/health").json()["status"] == "ok"
    assert "seed:ich_white_spots" in client.get("/clips").json()["clips"]


def test_analyze_recommend_feedback(tmp_path, monkeypatch):
    monkeypatch.setenv("AQUAWATCH_FEEDBACK", str(tmp_path / "fb.jsonl"))
    r = client.post("/analyze", data={"clip": "seed:ich_white_spots", "stages": "mock"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [a["label"] for a in body["report"]["alerts"]] == ["white_spots"]
    assert body["recommendations"]["products"]

    rec = client.post("/recommend", json=body["report"]).json()
    assert rec["issues"] == ["white_spots"]

    fb = client.post("/feedback", json={"clip_id": "ich_white_spots", "alert_index": 0, "correct": False})
    assert fb.status_code == 200, fb.text
    row = json.loads((tmp_path / "fb.jsonl").read_text().strip())
    assert row["label"] == "white_spots" and row["correct"] is False and row["source"] == "api"


def test_errors():
    assert client.post("/analyze", data={}).status_code == 422
    assert client.post("/analyze", data={"clip": "seed:nope", "stages": "mock"}).status_code == 400
    assert client.post("/feedback", json={"clip_id": "never", "alert_index": 0, "correct": True}).status_code == 404
