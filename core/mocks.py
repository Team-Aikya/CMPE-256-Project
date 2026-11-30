"""LOCKED (owner: P1). Mock implementation of every stage. Fixture-driven: they read the ground truth that
seed clips carry in `clip.meta`; for any other clip they return empty-but-valid results.
Mocks are NOT a reference implementation of the real logic; they only let everyone work in parallel."""
from __future__ import annotations

from core import interfaces as I
from core import labels as L
from core import synth
from core.schemas import Alert, Clip, Finding, Report, TrackSet


def _expected(clip: Clip, kind: str) -> list[dict]:
    exp = (clip.meta or {}).get("expected") or {}
    return [f for f in exp.get("findings", []) if f.get("kind") == kind]


def _mk_findings(clip: Clip, tracks: TrackSet, kind: str, source: str) -> list[Finding]:
    ids = {t.track_id for t in tracks.tracks}
    return [
        Finding(kind=kind, label=f["label"], confidence=0.9, t_start=0.0, t_end=clip.duration,
                track_id=f.get("track_id") if f.get("track_id") in ids else None,  # only reference tracks it was given
                evidence={"mock": True}, source=source)
        for f in _expected(clip, kind)
    ]


class MockPerception(I.Perception):
    def run(self, clip: Clip) -> TrackSet:
        spec = (clip.meta or {}).get("spec")
        if clip.source.startswith("synth:") and spec:
            return synth.make_tracks(spec)
        return TrackSet(clip_id=clip.clip_id, meta={"source": "mock-empty"})


class MockBehaviorAnalyzer(I.BehaviorAnalyzer):
    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]:
        return _mk_findings(clip, tracks, "behavior", "mock.behavior")


class MockDiseaseClassifier(I.DiseaseClassifier):
    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]:
        return _mk_findings(clip, tracks, "visual", "mock.disease")


class MockAlertFusion(I.AlertFusion):
    def run(self, clip: Clip, tracks: TrackSet, findings: list[Finding]) -> Report:
        groups: dict[tuple, list[Finding]] = {}
        for f in findings:
            groups.setdefault((f.label, f.track_id), []).append(f)
        alerts = []
        for (label, tid), fs in groups.items():
            alerts.append(Alert(
                label=label, severity=L.DEFAULT_SEVERITY[label],
                confidence=max(f.confidence for f in fs),
                t_start=min(f.t_start for f in fs), t_end=max(f.t_end for f in fs),
                track_ids=[] if tid is None else [tid],
                message=L.DESCRIPTIONS[label], evidence={"n_findings": len(fs)}))
        alerts.sort(key=lambda a: (-L.SEVERITY_RANK[a.severity], -a.confidence, a.label))
        return Report(clip_id=clip.clip_id, alerts=alerts, findings=list(findings), n_tracks=len(tracks.tracks))
