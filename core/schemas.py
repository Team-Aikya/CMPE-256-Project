"""LOCKED (owner: P1). Shared data contracts.

Conventions
- All box coordinates are NORMALIZED to [0, 1] (x to the right, y DOWN; y=0 is the water surface side).
- Time is in SECONDS from the start of the clip. `frame_idx` is the index in the ORIGINAL video.
- Only ADDITIVE OPTIONAL fields may be added (via SCHEMA-CHANGE question to P1). Put experimental
  data in the free-form `meta` / `evidence` dicts instead of asking for new fields.
- `from_dict` ignores unknown keys, so older code keeps working when optional fields are added.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields
from typing import Any, Iterator, Optional

from core import labels as L

SCHEMA_VERSION = "1.0"


def _known(cls, d: dict) -> dict:
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in d.items() if k in names}


@dataclass
class Box:
    frame_idx: int
    t: float
    x1: float
    y1: float
    x2: float
    y2: float
    conf: float = 1.0

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2

    @property
    def w(self) -> float:
        return self.x2 - self.x1

    @property
    def h(self) -> float:
        return self.y2 - self.y1

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d: dict) -> "Box":
        return cls(**_known(cls, d))


@dataclass
class FishTrack:
    track_id: int
    boxes: list[Box] = field(default_factory=list)  # sorted by frame_idx ascending
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"track_id": self.track_id, "boxes": [b.to_dict() for b in self.boxes], "meta": self.meta}

    @classmethod
    def from_dict(cls, d: dict) -> "FishTrack":
        return cls(
            track_id=int(d["track_id"]),
            boxes=[Box.from_dict(b) for b in d.get("boxes", [])],
            meta=dict(d.get("meta", {})),
        )


@dataclass
class TrackSet:
    clip_id: str
    tracks: list[FishTrack] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"clip_id": self.clip_id, "tracks": [t.to_dict() for t in self.tracks], "meta": self.meta}

    @classmethod
    def from_dict(cls, d: dict) -> "TrackSet":
        return cls(
            clip_id=d["clip_id"],
            tracks=[FishTrack.from_dict(t) for t in d.get("tracks", [])],
            meta=dict(d.get("meta", {})),
        )


@dataclass
class Finding:
    """One piece of evidence from a single detector (behavior OR visual)."""
    kind: str                    # "behavior" | "visual"
    label: str                   # from core.labels
    confidence: float            # 0..1, set by the PRODUCER of the finding
    t_start: float
    t_end: float
    track_id: Optional[int] = None
    evidence: dict[str, Any] = field(default_factory=dict)  # numbers that justify the finding
    snapshot_path: Optional[str] = None                      # image under data/snapshots/ (visual findings)
    source: str = ""                                         # e.g. "p3.behavior", "mock"
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d: dict) -> "Finding":
        return cls(**_known(cls, d))


@dataclass
class Alert:
    """What the user sees. Produced ONLY by AlertFusion (P3)."""
    label: str
    severity: str                # "info" | "warning" | "critical"
    confidence: float            # 0..1, set by AlertFusion
    t_start: float
    t_end: float
    track_ids: list[int] = field(default_factory=list)
    message: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d: dict) -> "Alert":
        return cls(**_known(cls, d))


@dataclass
class Report:
    clip_id: str
    alerts: list[Alert] = field(default_factory=list)      # ranked: severity desc, then confidence desc
    findings: list[Finding] = field(default_factory=list)  # raw findings kept for the UI / eval
    n_tracks: int = 0
    errors: list[str] = field(default_factory=list)        # stage failures caught by the orchestrator
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema_version": SCHEMA_VERSION,
            "clip_id": self.clip_id,
            "alerts": [a.to_dict() for a in self.alerts],
            "findings": [f.to_dict() for f in self.findings],
            "n_tracks": self.n_tracks,
            "errors": list(self.errors),
            "meta": self.meta,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Report":
        return cls(
            clip_id=d["clip_id"],
            alerts=[Alert.from_dict(a) for a in d.get("alerts", [])],
            findings=[Finding.from_dict(f) for f in d.get("findings", [])],
            n_tracks=int(d.get("n_tracks", 0)),
            errors=list(d.get("errors", [])),
            meta=dict(d.get("meta", {})),
        )


@dataclass
class Clip:
    """A video to analyse. `source` is a file path, or "synth:<clip_id>" for seed fixtures,
    or anything else (e.g. "empty:") for degenerate test clips -> zero frames."""
    clip_id: str
    source: str
    fps: float = 5.0
    width: int = 320
    height: int = 240
    n_frames: int = 0
    meta: dict[str, Any] = field(default_factory=dict)  # fixtures put "spec" and "expected" here

    @property
    def duration(self) -> float:
        return self.n_frames / self.fps if self.fps > 0 else 0.0

    def iter_frames(self, stride: int = 1) -> Iterator[tuple[int, float, Any]]:
        """Yield (frame_idx, t_seconds, BGR uint8 ndarray HxWx3). Never raises on a missing file."""
        from core import video
        yield from video.iter_frames(self, stride=stride)

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, d: dict) -> "Clip":
        return cls(**_known(cls, d))


# ----------------------------------------------------------------------------- validators
# Each returns a list of human-readable problems ([] == valid). Used by contract tests and the orchestrator.

def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validate_trackset(ts: Any, clip: Optional[Clip] = None) -> list[str]:
    if not isinstance(ts, TrackSet):
        return [f"expected TrackSet, got {type(ts).__name__}"]
    errs: list[str] = []
    if clip is not None and ts.clip_id != clip.clip_id:
        errs.append(f"clip_id mismatch: {ts.clip_id!r} != {clip.clip_id!r}")
    seen: set[int] = set()
    for tr in ts.tracks:
        if not isinstance(tr, FishTrack):
            errs.append("track is not FishTrack")
            continue
        if tr.track_id in seen:
            errs.append(f"duplicate track_id {tr.track_id}")
        seen.add(tr.track_id)
        last = -1
        for b in tr.boxes:
            vals = (b.t, b.x1, b.y1, b.x2, b.y2, b.conf)
            if not all(_finite(v) for v in vals):
                errs.append(f"track {tr.track_id}: non-finite box value")
                break
            if not (0 <= b.x1 <= b.x2 <= 1 and 0 <= b.y1 <= b.y2 <= 1):
                errs.append(f"track {tr.track_id}: box outside [0,1] or inverted at frame {b.frame_idx}")
                break
            if not (0 <= b.conf <= 1):
                errs.append(f"track {tr.track_id}: conf outside [0,1]")
                break
            if b.frame_idx <= last:
                errs.append(f"track {tr.track_id}: boxes not strictly ascending by frame_idx")
                break
            last = b.frame_idx
    return errs


def validate_findings(findings: Any, kind: Optional[str] = None, clip: Optional[Clip] = None,
                      tracks: Optional[TrackSet] = None) -> list[str]:
    if not isinstance(findings, list):
        return [f"expected list[Finding], got {type(findings).__name__}"]
    errs: list[str] = []
    ids = {t.track_id for t in tracks.tracks} if tracks is not None else None
    for i, f in enumerate(findings):
        if not isinstance(f, Finding):
            errs.append(f"[{i}] not a Finding")
            continue
        if f.kind not in L.KINDS:
            errs.append(f"[{i}] bad kind {f.kind!r}")
        elif kind is not None and f.kind != kind:
            errs.append(f"[{i}] kind {f.kind!r} but this stage must emit {kind!r}")
        if f.label not in L.ALL_LABELS:
            errs.append(f"[{i}] unknown label {f.label!r}")
        elif f.kind in L.KINDS and L.kind_of(f.label) != f.kind:
            errs.append(f"[{i}] label {f.label!r} does not belong to kind {f.kind!r}")
        if not (_finite(f.confidence) and 0 <= f.confidence <= 1):
            errs.append(f"[{i}] confidence outside [0,1]")
        if not (_finite(f.t_start) and _finite(f.t_end) and 0 <= f.t_start <= f.t_end):
            errs.append(f"[{i}] bad time window")
        elif clip is not None and clip.n_frames > 0 and f.t_end > clip.duration + 1.0:
            errs.append(f"[{i}] t_end beyond clip duration")
        if ids is not None and f.track_id is not None and f.track_id not in ids:
            errs.append(f"[{i}] track_id {f.track_id} not in the TrackSet it was given")
    return errs


def validate_report(r: Any, clip: Optional[Clip] = None) -> list[str]:
    if not isinstance(r, Report):
        return [f"expected Report, got {type(r).__name__}"]
    errs: list[str] = []
    if clip is not None and r.clip_id != clip.clip_id:
        errs.append(f"clip_id mismatch: {r.clip_id!r} != {clip.clip_id!r}")
    prev = None
    for i, a in enumerate(r.alerts):
        if not isinstance(a, Alert):
            errs.append(f"alert[{i}] not an Alert")
            continue
        if a.label not in L.ALL_LABELS:
            errs.append(f"alert[{i}] unknown label {a.label!r}")
        if a.severity not in L.SEVERITIES:
            errs.append(f"alert[{i}] bad severity {a.severity!r}")
            continue
        if not (_finite(a.confidence) and 0 <= a.confidence <= 1):
            errs.append(f"alert[{i}] confidence outside [0,1]")
            continue
        if not (_finite(a.t_start) and _finite(a.t_end) and 0 <= a.t_start <= a.t_end):
            errs.append(f"alert[{i}] bad time window")
        key = (L.SEVERITY_RANK[a.severity], a.confidence)
        if prev is not None and key > prev:
            errs.append(f"alert[{i}] out of order (must be severity desc, then confidence desc)")
        prev = key
    errs += validate_findings(r.findings)
    return errs
