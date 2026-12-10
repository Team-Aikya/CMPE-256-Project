"""Ablation and tuning experiments for the AquaWatch pipeline.   python scripts/run_ablations.py [--quick]

Every row is a real run of the full pipeline (core.orchestrator.Pipeline) on the 10 synthetic seed clips and the
16 real clips (10 FHA-MTT top-down, unlabeled; 6 Mixkit healthy side-view). Writes data/ablations.json.

What is measured, per configuration:
  seed_f1 / seed_precision / seed_recall   micro-averaged over (clip, label) on the seed clips (ground truth known)
  seed_normal_fa                           fraction of healthy seed clips that raised any alert
  healthy_clean / healthy_fa_per_min       Mixkit healthy clips with no alert, and false alarms per minute of video
  fha_alerts                               total alerts on the 10 unlabeled top-down clips (lower = fewer unvalidated alerts)
  fha_depth_alerts                         of those, surface_gasping / bottom_sitting (cannot be seen from above)
  visual_alerts_real                       white_spots / fin_damage / fungus_patch alerts on all 16 real clips
  fps_x                                    video seconds processed per wall second (whole pipeline)

Experiment groups:
  stages     which stages are real (mock <-> all real): contribution of each member's stage
  duration   P3 MIN_TRACK_DURATION_S sweep: the precision / false-alarm trade-off
  conf       P3 ALERT_MIN_CONF sweep
  view       P3 view-awareness on / off for top-down clips
  p4guards   P4 real-clip guards: crop-size floor, top-down fin gate, baseline fallback
  erratic    why erratic_swimming is missed: track-length gate x turn-rate threshold
Thresholds are patched in memory only; no source file is changed.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from core import fixtures  # noqa: E402
from core.orchestrator import Pipeline  # noqa: E402
from core.registry import Registry  # noqa: E402
from eval import build_scorecard  # noqa: E402
from p3 import thresholds as T  # noqa: E402
from p4 import config as C  # noqa: E402

VISUAL = {"white_spots", "fin_damage", "fungus_patch"}
DEPTH = {"surface_gasping", "bottom_sitting"}


@contextlib.contextmanager
def patched(module, params):
    old = {k: getattr(module, k) for k in params}
    try:
        for k, v in params.items():
            setattr(module, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(module, k, v)


def run(real: set, t_patch: dict, c_patch: dict, seed, real_clips) -> dict:
    with patched(T, t_patch), patched(C, c_patch):
        res = build_scorecard(Pipeline(Registry(real=real)), seed, real_clips)
    fha = [r for r in res["real_clips"] if r["clip"].startswith("fha_")]
    all_real = res["real_clips"]
    p, r, f = res["micro_precision_recall_f1"]
    sp = res["stage_speed_video_s_per_wall_s"]
    wall = sum(x["seconds"] for x in all_real) or 1e-9
    video = sum(c.duration for c in real_clips)
    return {
        "seed_precision": p, "seed_recall": r, "seed_f1": f,
        "seed_normal_fa": res["false_alarm_rate_on_normal_clips"],
        "healthy_clips": res["healthy_real"]["clips"], "healthy_clean": res["healthy_real"]["clean_clips"],
        "healthy_alerts": res["healthy_real"]["alerts"], "healthy_fa_per_min": res["healthy_real"]["false_alarms_per_min"],
        "fha_alerts": sum(len(x["got"]) for x in fha),
        "fha_depth_alerts": sum(1 for x in fha for l in x["got"] if l in DEPTH),
        "visual_alerts_real": sum(1 for x in all_real for l in x["got"] if l in VISUAL),
        "fps_x": round(video / wall, 2), "stage_errors": res["stage_errors"],
        "per_label_f1": {k: v[2] for k, v in res["per_label_prf"].items()},
    }


def configs(quick: bool):
    allr = {"perception", "behavior", "disease", "fusion"}
    cfg = [
        ("stages", "all mocks", set(), {}, {}),
        ("stages", "P2 only", {"perception"}, {}, {}),
        ("stages", "P2+P3", {"perception", "behavior", "fusion"}, {}, {}),
        ("stages", "P2+P4", {"perception", "disease"}, {}, {}),
        ("stages", "all real", allr, {}, {}),
    ]
    durations = [0.0, 4.0, 8.0] if quick else [0.0, 2.0, 4.0, 6.0, 8.0, 12.0]
    cfg += [("duration", f"{d:g}", allr, {"MIN_TRACK_DURATION_S": d}, {}) for d in durations]
    confs = [0.2, 0.35, 0.6] if quick else [0.2, 0.35, 0.5, 0.65, 0.8]
    cfg += [("conf", f"{c:g}", allr, {"ALERT_MIN_CONF": c}, {}) for c in confs]
    cfg += [("view", "view-aware (shipped)", allr, {}, {}), ("view", "view-blind", allr, {"DEPTHLESS_VIEWS": ()}, {})]
    pxs = [0, 48] if quick else [0, 16, 32, 48, 64]
    cfg += [("p4guards", f"min crop {px}px", allr, {}, {"REAL_MIN_CROP_PX": px}) for px in pxs]
    cfg += [("p4guards", "fin gate off (top-down)", allr, {}, {"SKIP_FIN_DAMAGE_TOP_DOWN": False}),
            ("p4guards", "baseline fallback on real", allr, {}, {"ALLOW_BASELINE_ON_REAL_VIDEO": True}),
            ("p4guards", "all guards off", allr, {}, {"REAL_MIN_CROP_PX": 16, "REAL_MIN_VALID_CROPS": 1, "REAL_MIN_FRAC_POSITIVE": 0.4,
                                                       "REAL_FINDING_MIN_CONF": 0.5, "SKIP_FIN_DAMAGE_TOP_DOWN": False})]
    cfg += [("erratic", f"gate {d:g}s, turn {t:g}", allr, {"MIN_TRACK_DURATION_S": d, "ERRATIC_TURN_PER_STEP": t}, {})
            for d, t in ([(8.0, 1.5), (0.0, 1.5), (8.0, 1.0), (4.0, 1.0)] if quick else
                         [(8.0, 1.5), (0.0, 1.5), (8.0, 1.2), (8.0, 1.0), (4.0, 1.0), (0.0, 1.0)])]
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="fewer sweep points")
    ap.add_argument("--groups", default="", help="comma list of groups to run (default: all); merges into an existing --out file")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "ablations.json"))
    args = ap.parse_args()
    seed, real_clips = fixtures.seed_clips(), fixtures.real_clips()
    rows = []
    want = {g for g in args.groups.split(",") if g}
    if want and os.path.isfile(args.out):  # rerun only some groups, keep the others
        rows = [r for r in json.load(open(args.out))["rows"] if r["group"] not in want]
    for group, name, real, tp, cp in configs(args.quick):
        if want and group not in want:
            continue
        t0 = time.perf_counter()
        r = run(real, tp, cp, seed, real_clips)
        r.update(group=group, name=name, real_stages=sorted(real), thresholds=tp or None,
                 p4_config={k: v for k, v in cp.items()} or None, wall_s=round(time.perf_counter() - t0, 1))
        rows.append(r)
        print(f"{group:9s} {name:28s} seedF1={r['seed_f1']:.3f} healthy_clean={r['healthy_clean']}/{r['healthy_clips']} "
              f"FA/min={r['healthy_fa_per_min']} fha={r['fha_alerts']} visual={r['visual_alerts_real']} ({r['wall_s']}s)", flush=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({"n_seed_clips": len(seed), "n_real_clips": len(real_clips), "rows": rows}, open(args.out, "w"), indent=1)
    print("wrote", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
