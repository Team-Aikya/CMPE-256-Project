"""User feedback on alerts ("right" / "wrong"), stored as JSON lines (owner: P1; read by p3.feedback).

One line per answer in data/feedback/feedback.jsonl (gitignored; override with env AQUAWATCH_FEEDBACK):
    {"ts", "clip_id", "label", "kind", "track_ids", "correct", "confidence", "features", "source"}
`features` is the rule input of the matching finding (scalars only), so P3 can re-tune thresholds from it.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Optional

from core import labels as L
from core.schemas import Report

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PATH = os.path.join(ROOT, "data", "feedback", "feedback.jsonl")


def feedback_path() -> str:
    return os.environ.get("AQUAWATCH_FEEDBACK") or DEFAULT_PATH


def _scalars(d: dict) -> dict[str, Any]:
    return {k: v for k, v in (d or {}).items() if isinstance(v, (int, float, str, bool)) or v is None}


def alert_features(report: Report, alert) -> dict[str, Any]:
    """Evidence of the finding behind `alert` (same label, overlapping track), scalars only."""
    for f in report.findings:
        if f.label == alert.label and (f.track_id is None or not alert.track_ids or f.track_id in alert.track_ids):
            return _scalars(f.evidence)
    return {}


def record(report: Report, alert_index: int, correct: bool, source: str = "ui",
           path: Optional[str] = None) -> dict[str, Any]:
    """Append one answer for report.alerts[alert_index] and return the stored row."""
    a = report.alerts[alert_index]
    row = {"ts": time.time(), "clip_id": report.clip_id, "label": a.label, "kind": L.kind_of(a.label),
           "track_ids": list(a.track_ids), "correct": bool(correct), "confidence": round(float(a.confidence), 4),
           "features": alert_features(report, a), "source": source}
    path = path or feedback_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    return row


def load(path: Optional[str] = None) -> list[dict[str, Any]]:
    path = path or feedback_path()
    if not os.path.isfile(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows
