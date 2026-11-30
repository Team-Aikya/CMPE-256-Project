"""Rule-based behavior-analysis stage owned by P3."""
from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from core import interfaces as I
from core import labels as L
from core.schemas import Clip, Finding, FishTrack, TrackSet
from p3.features import group_features, track_features
from p3 import thresholds as T
from p3.rules import RULES


def _track_window(track: FishTrack) -> tuple[float, float]:
    """Return the track's observed time window without changing its boxes."""
    try:
        boxes = sorted(
            list(getattr(track, "boxes", []) or []),
            key=lambda box: (float(box.t), int(box.frame_idx)),
        )
        if not boxes:
            return 0.0, 0.0
        start = max(float(boxes[0].t), 0.0)
        end = max(float(boxes[-1].t), start)
        if not (math.isfinite(start) and math.isfinite(end)):
            return 0.0, 0.0
        return start, end
    except Exception:
        return 0.0, 0.0


def _clip_view(clip: Clip) -> str | None:
    """Return the camera view from ``clip.meta`` (None means the default side view)."""
    try:
        view = (getattr(clip, "meta", None) or {}).get("view")
    except AttributeError:
        return None
    return view if isinstance(view, str) else None


def _depth_zones_valid(clip: Clip) -> bool:
    """True when image y maps to water depth, so surface/bottom zones can be judged."""
    return _clip_view(clip) not in T.DEPTHLESS_VIEWS


def _feature_bundle(track: FishTrack, clip: Clip, group: dict[str, Any], n_tracks: int) -> dict[str, Any]:
    """Combine per-track and group features for one rule evaluation."""
    features = dict(track_features(track, clip))
    start, end = _track_window(track)
    features.update({
        "t_start": start,
        "t_end": end,
        "view": _clip_view(clip),
        "depth_zones_valid": _depth_zones_valid(clip),
        "group_median_speed": group.get("median_speed", 0.0),
        "n_tracks": n_tracks,
        "isolation_eligible": bool(group.get("isolation_eligible", False)),
    })
    per_track = group.get("per_track", {})
    try:
        features.update(dict(per_track.get(int(track.track_id), {})))
    except (AttributeError, TypeError, ValueError):
        pass
    return features


def _merge_findings(findings: Iterable[Finding]) -> list[Finding]:
    """Merge overlapping windows for the same behavior label and track."""
    grouped: dict[tuple[str, int | None], list[Finding]] = {}
    for finding in findings:
        grouped.setdefault((finding.label, finding.track_id), []).append(finding)

    merged: list[Finding] = []
    for (label, track_id), values in grouped.items():
        ordered = sorted(values, key=lambda item: (item.t_start, item.t_end, -item.confidence))
        current = ordered[0]
        for finding in ordered[1:]:
            if finding.t_start <= current.t_end:
                evidence = dict(current.evidence)
                evidence.update(finding.evidence)
                evidence["merged_count"] = int(evidence.get("merged_count", 1)) + 1
                current = Finding(
                    kind="behavior",
                    label=label,
                    confidence=max(current.confidence, finding.confidence),
                    t_start=min(current.t_start, finding.t_start),
                    t_end=max(current.t_end, finding.t_end),
                    track_id=track_id,
                    evidence=evidence,
                    source="p3.behavior",
                )
            else:
                merged.append(current)
                current = finding
        merged.append(current)

    return sorted(
        merged,
        key=lambda item: (
            item.t_start,
            item.t_end,
            item.label,
            -1 if item.track_id is None else item.track_id,
        ),
    )


class BehaviorAnalyzer(I.BehaviorAnalyzer):
    """Compute track/group features and emit scored behavior findings."""

    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]:
        """Apply every P3 behavior rule without mutating inputs or raising."""
        try:
            if clip is None or tracks is None:
                return []
            track_list = list(getattr(tracks, "tracks", []) or [])
            if not track_list:
                return []

            group = group_features(tracks, clip)
            # Top-down footage shows neither surface nor floor: skip depth-zone labels.
            skipped = set() if _depth_zones_valid(clip) else set(T.DEPTH_ZONE_LABELS)
            findings: list[Finding] = []
            for track in track_list:
                per_track_features = track_features(track, clip)
                if per_track_features.get("too_short"):
                    continue
                # Fragments (often tracker ID flicker) are too short to show a sustained behavior.
                if float(per_track_features.get("duration_s", 0.0)) < T.MIN_TRACK_DURATION_S:
                    continue
                features = _feature_bundle(track, clip, group, len(track_list))
                for label, rule in RULES.items():
                    if label not in L.BEHAVIOR_LABELS or label in skipped:
                        continue
                    fired, score, rule_evidence, t_start, t_end = rule(features)
                    if not fired:
                        continue
                    evidence = dict(features)
                    evidence.update(rule_evidence)
                    findings.append(Finding(
                        kind="behavior",
                        label=label,
                        confidence=max(0.0, min(float(score), 1.0)),
                        t_start=max(float(t_start), 0.0),
                        t_end=max(float(t_end), float(t_start), 0.0),
                        track_id=int(track.track_id),
                        evidence=evidence,
                        source="p3.behavior",
                    ))
            return _merge_findings(findings)
        except Exception:
            return []
