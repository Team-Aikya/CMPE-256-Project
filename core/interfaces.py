"""LOCKED (owner: P1). The four stage interfaces. Real classes MUST subclass these.

Rules for every implementation
- Constructor takes NO arguments (load weights/config inside, lazily if heavy).
- run() must NEVER raise on empty, missing-file or odd input; return the empty-but-valid result instead.
- run() must not mutate its inputs.
- No imports from another member's package (p1..p4). Import only from `core`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from core.schemas import Clip, Finding, Report, TrackSet


class Perception(ABC):
    """P2. Video -> fish boxes with stable track ids."""
    stage = "perception"

    @abstractmethod
    def run(self, clip: Clip) -> TrackSet: ...


class BehaviorAnalyzer(ABC):
    """P3. Tracks -> behavior findings (kind="behavior" only)."""
    stage = "behavior"

    @abstractmethod
    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]: ...


class DiseaseClassifier(ABC):
    """P4. Frames + tracks -> visual findings (kind="visual" only)."""
    stage = "disease"

    @abstractmethod
    def run(self, clip: Clip, tracks: TrackSet) -> list[Finding]: ...


class AlertFusion(ABC):
    """P3. All findings -> ranked alerts + Report. Only stage allowed to create Alerts."""
    stage = "fusion"

    @abstractmethod
    def run(self, clip: Clip, tracks: TrackSet, findings: list[Finding]) -> Report: ...


INTERFACES = {
    "perception": Perception,
    "behavior": BehaviorAnalyzer,
    "disease": DiseaseClassifier,
    "fusion": AlertFusion,
}
