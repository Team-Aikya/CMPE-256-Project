"""Automated threshold tuning for the P3 behavior rules (report items: AutoML, k-fold testing, HPC, interpretability).

The behavior "model" is a set of rules whose parameters live in ``p3/thresholds.py``. This module treats those
parameters as hyperparameters and:

* **AutoML**: random search over a threshold grid, scored by micro-F1 on behavior labels (``search``).
* **k-fold CV**: GroupKFold by clip (jittered copies of one clip never span train and test), tuning on the train
  folds and scoring on the held-out fold, next to the shipped thresholds (``cross_validate``).
* **HPC**: candidate evaluation fans out over CPU cores with a process pool; ``--bench`` times 1 core vs N.
* **Interpretability**: permutation feature importance, i.e. shuffle one feature across tracks and measure the
  F1 drop of the shipped rules (``permutation_importance``).

It never edits ``p3/thresholds.py``; it writes suggestions to ``data/p3/``. Track features are computed once per
sample, then only the cheap rules are re-run per candidate.

    python -m p3.autotune                  # full run, writes data/p3/autotune.{json,md}
    python -m p3.autotune --quick          # small settings (used by tests)
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Iterable, Iterator, Optional

from core import fixtures
from core import labels as L
from core.mocks import MockPerception
from core.schemas import Box, FishTrack, TrackSet
from p3 import thresholds as T
from p3.behavior import _depth_zones_valid, _feature_bundle
from p3.features import group_features, track_features
from p3.rules import RULES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "p3")

# Hyperparameter grid (values around the shipped ones; the shipped value is always included).
SEARCH_SPACE: dict[str, list[float]] = {
    "SLOW": [0.02, 0.03, 0.04, 0.06],
    "SLOW_P90": [0.08, 0.10, 0.15],
    "LETHARGY_ABS": [0.008, 0.010, 0.015, 0.020],
    "LETHARGY_REL": [0.30, 0.40, 0.50],
    "ISO_DIST": [0.30, 0.38, 0.45],
    "BOTTOM_FRACTION": [0.60, 0.70, 0.80],
    "TOP_FRACTION": [0.50, 0.60, 0.70],
    "ERRATIC_TURN_PER_STEP": [1.20, 1.50, 1.80],
}
# Features the rules read; used for permutation importance.
IMPORTANCE_FEATURES = ("median_speed", "p90_speed", "frac_top", "frac_bottom", "heading_change_rate",
                       "mean_turn_per_step", "mean_nn_distance", "group_median_speed", "duration_s")
BEHAVIOR = tuple(L.BEHAVIOR_LABELS)


def shipped_params() -> dict[str, float]:
    return {k: float(getattr(T, k)) for k in SEARCH_SPACE}


@contextlib.contextmanager
def patched(params: dict[str, float]) -> Iterator[None]:
    """Temporarily set thresholds (rules read ``T.<NAME>`` at call time)."""
    old = {k: getattr(T, k) for k in params}
    try:
        for k, v in params.items():
            setattr(T, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(T, k, v)


# ----------------------------------------------------------------------------- dataset
def _jitter(tracks: TrackSet, rng: random.Random, sigma: float = 0.004, drop: float = 0.10) -> TrackSet:
    """Same perturbation as the P3-06 robustness test: box jitter plus random box drops."""
    out = []
    for tr in tracks.tracks:
        boxes = []
        for b in tr.boxes:
            if rng.random() < drop and len(tr.boxes) - len(boxes) > 3:
                continue
            hw, hh = b.w / 2.0, b.h / 2.0
            cx = min(max(b.cx + rng.gauss(0.0, sigma), hw), 1.0 - hw)
            cy = min(max(b.cy + rng.gauss(0.0, sigma), hh), 1.0 - hh)
            boxes.append(Box(frame_idx=b.frame_idx, t=b.t, x1=cx - hw, y1=cy - hh, x2=cx + hw, y2=cy + hh, conf=b.conf))
        out.append(FishTrack(track_id=tr.track_id, boxes=boxes, meta=dict(tr.meta)))
    return TrackSet(clip_id=tracks.clip_id, tracks=out, meta=dict(tracks.meta))


def sample_from(clip, tracks: TrackSet, expected: Iterable[str], group: str) -> dict[str, Any]:
    """Precompute the rule inputs for one (clip, tracks) pair."""
    g = group_features(tracks, clip)
    bundles = []
    for tr in tracks.tracks:
        if track_features(tr, clip).get("too_short"):
            continue
        b = _feature_bundle(tr, clip, g, len(tracks.tracks))
        b.pop("speed_series", None)
        bundles.append(b)
    return {"group": group, "expected": sorted(set(expected)), "depth_valid": _depth_zones_valid(clip),
            "bundles": bundles}


def build_dataset(n_jitter: int = 4, seed: int = 20261130) -> list[dict[str, Any]]:
    """Seed clips with ground-truth tracks, plus ``n_jitter`` perturbed copies of each."""
    perception, rng, data = MockPerception(), random.Random(seed), []
    for clip in fixtures.seed_clips():
        exp = [f["label"] for f in clip.meta["expected"]["findings"] if f["kind"] == "behavior"]
        base = perception.run(clip)
        data.append(sample_from(clip, base, exp, clip.clip_id))
        for _ in range(n_jitter):
            data.append(sample_from(clip, _jitter(copy.deepcopy(base), rng), exp, clip.clip_id))
    return data


# ----------------------------------------------------------------------------- model + metric
def predict(sample: dict[str, Any]) -> set[str]:
    """Behavior labels the rules fire for one sample under the CURRENT thresholds."""
    fired = set()
    for b in sample["bundles"]:
        if float(b.get("duration_s", 0.0)) < T.MIN_TRACK_DURATION_S:
            continue
        for label, rule in RULES.items():
            if label in fired or (not sample["depth_valid"] and label in T.DEPTH_ZONE_LABELS):
                continue
            if rule(b)[0]:
                fired.add(label)
    return fired


def score(data: list[dict[str, Any]], params: Optional[dict[str, float]] = None) -> dict[str, float]:
    """Micro precision/recall/F1 over (sample, behavior label) plus the false-alarm rate on healthy samples."""
    tp = fp = fn = 0
    normal = false_alarm = 0
    with patched(params or {}):
        for s in data:
            pred, exp = predict(s), set(s["expected"])
            tp, fp, fn = tp + len(pred & exp), fp + len(pred - exp), fn + len(exp - pred)
            if not exp:
                normal += 1
                false_alarm += bool(pred)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1, "false_alarm_rate": false_alarm / normal if normal else 0.0}


def _objective(m: dict[str, float]) -> float:
    return m["f1"] - 0.5 * m["false_alarm_rate"]


# ----------------------------------------------------------------------------- AutoML search (parallel)
def candidates(n_trials: int, seed: int = 0) -> list[dict[str, float]]:
    """Shipped thresholds first, then ``n_trials - 1`` distinct random grid points."""
    rng, base = random.Random(seed), shipped_params()
    out, seen = [base], {tuple(base.values())}
    for _ in range(n_trials * 20):
        if len(out) >= n_trials:
            break
        c = {k: rng.choice(v) for k, v in SEARCH_SPACE.items()}
        if tuple(c.values()) not in seen:
            seen.add(tuple(c.values()))
            out.append(c)
    return out


_WORKER_DATA: list[dict[str, Any]] = []


def _init_worker(data):
    global _WORKER_DATA
    _WORKER_DATA = data


def _eval_chunk(chunk: list[dict[str, float]]) -> list[float]:
    return [_objective(score(_WORKER_DATA, c)) for c in chunk]


def evaluate_all(data, cands, workers: int = 1) -> list[float]:
    """Objective for every candidate; ``workers > 1`` spreads chunks over a process pool (HPC)."""
    if workers <= 1:
        return [_objective(score(data, c)) for c in cands]
    size = max(1, len(cands) // (workers * 4))
    chunks = [cands[i:i + size] for i in range(0, len(cands), size)]
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(data,)) as ex:
        return [v for part in ex.map(_eval_chunk, chunks) for v in part]


def search(data, n_trials: int = 300, workers: int = 1, seed: int = 0) -> tuple[dict[str, float], float]:
    """Best candidate. Ties keep the earliest, so the shipped thresholds win unless something is strictly better."""
    cands = candidates(n_trials, seed)
    vals = evaluate_all(data, cands, workers)
    best = max(range(len(cands)), key=lambda i: (vals[i], -i))
    return cands[best], vals[best]


# ----------------------------------------------------------------------------- k-fold CV
def group_folds(data, k: int) -> list[tuple[list[int], list[int]]]:
    groups = sorted({s["group"] for s in data})
    folds = [groups[i::k] for i in range(k)]
    out = []
    for test_groups in folds:
        test = [i for i, s in enumerate(data) if s["group"] in test_groups]
        train = [i for i, s in enumerate(data) if s["group"] not in test_groups]
        out.append((train, test))
    return out


def cross_validate(data, k: int = 5, n_trials: int = 300, workers: int = 1) -> dict[str, Any]:
    rows = []
    for fold, (tr, te) in enumerate(group_folds(data, k)):
        train, test = [data[i] for i in tr], [data[i] for i in te]
        best, _ = search(train, n_trials, workers, seed=fold)
        rows.append({"fold": fold, "test_clips": sorted({s["group"] for s in test}),
                     "tuned": score(test, best), "shipped": score(test), "params": best})

    def agg(key, metric):
        vals = [r[key][metric] for r in rows]
        return {"mean": statistics.mean(vals), "std": statistics.pstdev(vals)}

    return {"k": k, "folds": rows,
            "summary": {key: {m: agg(key, m) for m in ("f1", "precision", "recall", "false_alarm_rate")}
                        for key in ("tuned", "shipped")}}


# ----------------------------------------------------------------------------- interpretability
def permutation_importance(data, repeats: int = 10, seed: int = 0) -> dict[str, dict[str, float]]:
    """F1 drop of the shipped rules when one feature is shuffled across all tracks (bigger drop = more important)."""
    base = score(data)["f1"]
    rng, out = random.Random(seed), {}
    for feat in IMPORTANCE_FEATURES:
        drops = []
        for _ in range(repeats):
            shuffled = copy.deepcopy(data)
            slots = [b for s in shuffled for b in s["bundles"] if feat in b]
            vals = [b[feat] for b in slots]
            rng.shuffle(vals)
            for b, v in zip(slots, vals):
                b[feat] = v
            drops.append(base - score(shuffled)["f1"])
        out[feat] = {"mean_drop": statistics.mean(drops), "std": statistics.pstdev(drops)}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["mean_drop"]))


# ----------------------------------------------------------------------------- report
def benchmark(data, n_trials: int, workers: int) -> dict[str, float]:
    cands = candidates(n_trials)
    t0 = time.perf_counter()
    evaluate_all(data, cands, 1)
    t1 = time.perf_counter()
    evaluate_all(data, cands, workers)
    t2 = time.perf_counter()
    return {"trials": len(cands), "workers": workers, "serial_s": t1 - t0, "parallel_s": t2 - t1,
            "speedup": (t1 - t0) / max(t2 - t1, 1e-9)}


def to_markdown(res: dict[str, Any]) -> str:
    s = res["cv"]["summary"]
    f = lambda d: f"{d['mean']:.3f} ± {d['std']:.3f}"  # noqa: E731
    lines = ["# P3 autotune report", "",
             f"Dataset: {res['n_samples']} samples ({res['n_clips']} seed clips x {res['n_jitter'] + 1} copies, "
             "jittered boxes + dropped boxes).", "",
             f"## {res['cv']['k']}-fold cross-validation (grouped by clip)", "",
             "| thresholds | F1 | precision | recall | false-alarm rate |", "|---|---|---|---|---|"]
    for key in ("shipped", "tuned"):
        lines.append(f"| {key} | {f(s[key]['f1'])} | {f(s[key]['precision'])} | {f(s[key]['recall'])} | "
                     f"{f(s[key]['false_alarm_rate'])} |")
    lines += ["", "## AutoML search on all data", "",
              f"Random search, {res['search']['trials']} candidates, objective = F1 - 0.5 x false-alarm rate.", "",
              f"Shipped objective {res['search']['shipped_objective']:.3f}, best {res['search']['best_objective']:.3f}.",
              "", "| threshold | shipped | best |", "|---|---|---|"]
    for k, v in res["search"]["best"].items():
        lines.append(f"| {k} | {res['search']['shipped'][k]} | {v} |")
    lines += ["", "## Permutation feature importance (shipped thresholds)", "",
              "| feature | mean F1 drop | std |", "|---|---|---|"]
    for k, v in res["importance"].items():
        lines.append(f"| {k} | {v['mean_drop']:.3f} | {v['std']:.3f} |")
    if res.get("bench"):
        b = res["bench"]
        lines += ["", "## HPC: parallel candidate evaluation", "",
                  f"{b['trials']} candidates: 1 core {b['serial_s']:.2f} s, {b['workers']} cores "
                  f"{b['parallel_s']:.2f} s, speed-up {b['speedup']:.2f}x."]
    lines += ["", "Suggestions only: `p3/thresholds.py` is not changed by this script.", ""]
    return "\n".join(lines)


def run(n_jitter=4, trials=300, folds=5, workers=None, repeats=10, bench=True, out_dir=OUT_DIR) -> dict[str, Any]:
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    data = build_dataset(n_jitter)
    best, best_obj = search(data, trials, workers)
    res = {"n_samples": len(data), "n_clips": len({s["group"] for s in data}), "n_jitter": n_jitter,
           "cv": cross_validate(data, folds, trials, workers),
           "search": {"trials": trials, "best": best, "best_objective": best_obj, "shipped": shipped_params(),
                      "shipped_objective": _objective(score(data))},
           "importance": permutation_importance(data, repeats),
           "bench": benchmark(data, max(trials, 2000), workers) if bench and workers > 1 else None}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "autotune.json"), "w") as fh:
            json.dump(res, fh, indent=1)
        with open(os.path.join(out_dir, "autotune.md"), "w") as fh:
            fh.write(to_markdown(res))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="p3.autotune", description=__doc__.split("\n")[0])
    ap.add_argument("--quick", action="store_true", help="small settings for a fast smoke run")
    ap.add_argument("--trials", type=int, default=300)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--jitter", type=int, default=4, help="perturbed copies per seed clip")
    ap.add_argument("--workers", type=int, default=None, help="processes (default: CPU count - 1)")
    ap.add_argument("--no-bench", action="store_true", help="skip the 1-core vs N-core timing")
    a = ap.parse_args(argv)
    if a.quick:
        a.trials, a.jitter, a.no_bench = 20, 1, True
    res = run(a.jitter, a.trials, a.folds, a.workers, repeats=3 if a.quick else 10, bench=not a.no_bench)
    print(to_markdown(res))
    print(f"Wrote {os.path.relpath(os.path.join(OUT_DIR, 'autotune.md'), ROOT)} and autotune.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
