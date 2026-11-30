"""Shared logic for the CLI and the UI (owner: P1). Kept free of argparse/streamlit so it is unit-testable."""
from __future__ import annotations

import json
import os
import shutil
from typing import Optional

from core import fixtures, video
from core.orchestrator import Pipeline
from core.registry import STAGES, Registry, RegistryError, RegistryMissing, make, parse_real
from core.schemas import Clip, Report, TrackSet
from p1.render import render_annotated
from recommender import recommend

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve_clip(spec: str) -> Clip:
    """`seed:<id>`, `real:<id>` (from resources/benchmark/real_clips.json) or a video file path."""
    kind, _, name = spec.partition(":")
    if kind == "seed":
        for c in fixtures.seed_clips():
            if c.clip_id == name:
                return c
        raise ValueError(f"unknown seed clip {name!r}; choices: {[c.clip_id for c in fixtures.seed_clips()]}")
    if kind == "real":
        for c in fixtures.real_clips():
            if c.clip_id == name:
                return c
        raise ValueError(f"unknown or missing real clip {name!r}; choices: {[c.clip_id for c in fixtures.real_clips()]}")
    if not os.path.isfile(spec):
        raise ValueError(f"video file not found: {spec}")
    clip = video.clip_from_video(spec)
    if clip.n_frames <= 0:
        raise ValueError(f"cannot read any frames from {spec}")
    return clip


def available_clips() -> dict[str, str]:
    """label -> spec for the UI/CLI pickers."""
    out = {f"seed: {c.clip_id}": f"seed:{c.clip_id}" for c in fixtures.seed_clips()}
    out.update({f"real: {c.clip_id}": f"real:{c.clip_id}" for c in fixtures.real_clips()})
    return out


def real_available() -> dict[str, Optional[str]]:
    """stage -> None if the real class loads, else the reason it does not."""
    out: dict[str, Optional[str]] = {}
    for stage in STAGES:
        try:
            make(stage, real=True)
            out[stage] = None
        except (RegistryMissing, RegistryError) as e:
            out[stage] = str(e)
    return out


def analyze(clip: Clip, real: Optional[set[str]] = None) -> tuple[Report, TrackSet]:
    """Run the pipeline. `real=None` reads env REAL."""
    pipe = Pipeline(Registry(real=real))
    report = pipe.analyze(clip)
    return report, pipe.last_tracks or TrackSet(clip_id=clip.clip_id)


def write_outputs(clip: Clip, tracks: TrackSet, report: Report, out_dir: str) -> dict[str, str]:
    """Write report.json, annotated.mp4 and snapshots/ into out_dir. Returns the paths written."""
    os.makedirs(out_dir, exist_ok=True)
    data = report.to_dict()
    snap_dir = os.path.join(out_dir, "snapshots")
    for f in data["findings"]:
        sp = f.get("snapshot_path")
        if sp:
            src = sp if os.path.isabs(sp) else os.path.join(ROOT, sp)
            if os.path.isfile(src):
                os.makedirs(snap_dir, exist_ok=True)
                dst = os.path.join(snap_dir, os.path.basename(src))
                shutil.copyfile(src, dst)
                f["snapshot_path"] = os.path.join("snapshots", os.path.basename(src))
    paths = {"report": os.path.join(out_dir, "report.json")}
    with open(paths["report"], "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    paths["recommendations"] = os.path.join(out_dir, "recommendations.json")
    with open(paths["recommendations"], "w", encoding="utf-8") as fh:
        json.dump(recommend(report).to_dict(), fh, indent=1)
    paths["video"] = render_annotated(clip, tracks, report, os.path.join(out_dir, "annotated.mp4"))
    if os.path.isdir(snap_dir):
        paths["snapshots"] = snap_dir
    return paths


def summary_lines(report: Report) -> list[str]:
    lines = [f"clip {report.clip_id}: {len(report.alerts)} alert(s), {report.n_tracks} track(s)"]
    for a in report.alerts:
        lines.append(f"  [{a.severity.upper():8}] {a.label} {a.t_start:.1f}-{a.t_end:.1f}s "
                     f"conf {a.confidence:.2f}: {a.message}")
    if not report.alerts:
        lines.append("  no alerts")
    for e in report.errors:
        lines.append(f"  ERROR {e}")
    return lines


def parse_real_arg(arg: Optional[str]) -> Optional[set[str]]:
    """None -> use env REAL; '' -> all mocks."""
    return None if arg is None else parse_real(arg)
