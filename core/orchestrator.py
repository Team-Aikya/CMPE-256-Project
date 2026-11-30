"""LOCKED (owner: P1). The one and only pipeline driver (CLI, UI, eval and tests all use it).

perception -> (behavior, disease) -> fusion. A stage that raises is recorded in Report.errors and replaced
by an empty result, so the demo never crashes; tests assert `errors == []` to catch real bugs.
"""
from __future__ import annotations

import time
from typing import Optional

from core.registry import Registry
from core.schemas import Clip, Finding, Report, TrackSet


class Pipeline:
    def __init__(self, registry: Optional[Registry] = None):
        self.registry = registry or Registry()
        self.last_tracks: Optional[TrackSet] = None  # tracks of the latest analyze() (renderer / UI read it)

    def analyze(self, clip: Clip) -> Report:
        errors: list[str] = []
        timings: dict[str, float] = {}

        def call(stage: str, default, *args):
            t0 = time.perf_counter()
            try:
                return self.registry.get(stage).run(*args)
            except Exception as e:  # noqa: BLE001 - deliberate catch-all, recorded below
                errors.append(f"{stage}: {type(e).__name__}: {e}")
                return default
            finally:
                timings[stage] = round(time.perf_counter() - t0, 4)

        tracks = call("perception", TrackSet(clip_id=clip.clip_id), clip)
        if not isinstance(tracks, TrackSet):
            errors.append(f"perception: returned {type(tracks).__name__}, expected TrackSet")
            tracks = TrackSet(clip_id=clip.clip_id)
        self.last_tracks = tracks
        findings: list[Finding] = []
        for stage in ("behavior", "disease"):
            out = call(stage, [], clip, tracks)
            if isinstance(out, list):
                findings += out
            else:
                errors.append(f"{stage}: returned {type(out).__name__}, expected list")
        report = call("fusion", Report(clip_id=clip.clip_id, findings=findings, n_tracks=len(tracks.tracks)),
                      clip, tracks, findings)
        if not isinstance(report, Report):
            errors.append(f"fusion: returned {type(report).__name__}, expected Report")
            report = Report(clip_id=clip.clip_id, findings=findings, n_tracks=len(tracks.tracks))
        report.errors = list(report.errors) + errors
        report.meta = {**report.meta, "modes": self.registry.modes(), "timings_s": timings}
        return report
