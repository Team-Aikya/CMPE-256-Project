"""CLI (owner: P1, task P1-05).
  python -m p1.cli analyze seed:mixed_sick_fish
  python -m p1.cli analyze path/to/tank.mp4 --real all --out data/out/tank
  python -m p1.cli list
`--real` takes the same values as env REAL (default: env REAL, else all mocks).
"""
from __future__ import annotations

import argparse
import os
import re
import sys

from p1 import runner
from recommender import format_text, recommend


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="p1.cli", description="AquaWatch: analyze an aquarium video.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="analyze a video file, seed:<id> or real:<id>")
    a.add_argument("video")
    a.add_argument("--out", help="output folder (default data/out/<clip_id>)")
    a.add_argument("--real", help="stages to run for real: perception,behavior,disease,fusion | p2,p3 | all")
    a.add_argument("--no-advice", action="store_true", help="do not print product suggestions")
    sub.add_parser("list", help="list the seed and real clips that can be analyzed")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        for label, spec in runner.available_clips().items():
            print(f"{spec}\t{label}")
        return 0
    try:
        clip = runner.resolve_clip(args.video)
        real = runner.parse_real_arg(args.real)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    report, tracks = runner.analyze(clip, real)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", clip.clip_id)
    out = args.out or os.path.join(runner.ROOT, "data", "out", safe)
    paths = runner.write_outputs(clip, tracks, report, out)
    print("\n".join(runner.summary_lines(report)))
    if not args.no_advice:
        print("\n".join(format_text(recommend(report))))
    print(f"modes: {report.meta.get('modes')}")
    for k, v in paths.items():
        print(f"{k}: {v}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
