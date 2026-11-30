"""Shared contract checks (owner: P1). Run against mocks in test-harness and against REAL classes in test-pN."""
from __future__ import annotations

import os

import pytest

from core import fixtures
from core import interfaces as I
from core import schemas as S
from core.registry import Registry
from core.schemas import Box, Clip, FishTrack, TrackSet

STRICT = os.environ.get("STRICT") == "1"


def skip_or_fail(msg: str):
    """Missing real class: skip normally, fail under STRICT=1 (the handoff gate)."""
    if STRICT:
        pytest.fail(f"STRICT: {msg}")
    pytest.skip(msg)


def _mocks() -> Registry:
    return Registry(real=set())


def all_clips() -> list[Clip]:
    return fixtures.seed_clips() + [fixtures.empty_clip(), fixtures.missing_file_clip()]


def odd_tracksets(clip: Clip) -> list[TrackSet]:
    one = FishTrack(track_id=1, boxes=[Box(0, 0.0, 0.4, 0.4, 0.5, 0.45)])
    return [TrackSet(clip_id=clip.clip_id), TrackSet(clip_id=clip.clip_id, tracks=[one])]


def _tracks_for(clip: Clip) -> TrackSet:
    return _mocks().get("perception").run(clip)  # ground truth for seed clips, empty otherwise


def check_stage(stage: str, inst) -> None:
    """Assert `inst` honours the contract of `stage`. Raises AssertionError with a readable message."""
    assert isinstance(inst, I.INTERFACES[stage]), f"{type(inst).__name__} must subclass core.interfaces.{I.INTERFACES[stage].__name__}"
    for clip in all_clips():
        tracks = _tracks_for(clip)
        if stage == "perception":
            out = inst.run(clip)
            errs = S.validate_trackset(out, clip)
        elif stage in ("behavior", "disease"):
            kind = "behavior" if stage == "behavior" else "visual"
            out = inst.run(clip, tracks)
            errs = S.validate_findings(out, kind=kind, clip=clip, tracks=tracks)
            for odd in odd_tracksets(clip):  # odd input must not raise
                errs += S.validate_findings(inst.run(clip, odd), kind=kind, clip=clip, tracks=odd)
        elif stage == "fusion":
            m = _mocks()
            findings = m.get("behavior").run(clip, tracks) + m.get("disease").run(clip, tracks)
            out = inst.run(clip, tracks, findings)
            errs = S.validate_report(out, clip)
            assert not S.validate_report(inst.run(clip, tracks, []), clip), "fusion must handle an empty findings list"
            for odd in odd_tracksets(clip):
                assert not S.validate_report(inst.run(clip, odd, findings), clip), "fusion must handle odd tracks"
        else:
            raise KeyError(stage)
        assert not errs, f"[{stage}] clip={clip.clip_id}: " + "; ".join(errs[:5])
