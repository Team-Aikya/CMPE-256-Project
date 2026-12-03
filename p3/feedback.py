"""Feedback loop for the behavior rules: re-tune thresholds from users' "alert right / wrong" answers.

Reads the JSON lines written by the UI / API (default data/feedback/feedback.jsonl, env AQUAWATCH_FEEDBACK).
Each behavior answer carries the rule input (`features`), so we can ask, for any candidate thresholds, "would this
rule still fire on that fish?" and compare with the user's answer. The search (p3.autotune) maximizes

    seed objective (F1 - 0.5 x false-alarm rate on seed clips)  +  feedback agreement

so user answers move thresholds only as far as the seed benchmark allows. Ties keep the shipped thresholds.
Writes suggestions to data/p3/suggested_thresholds.json; it never edits p3/thresholds.py.

    python -m p3.feedback [--path FILE] [--trials N]
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Any, Optional

from core import labels as L
from p3 import autotune as A
from p3 import thresholds as T
from p3.rules import RULES

DEFAULT_PATH = os.path.join(A.ROOT, "data", "feedback", "feedback.jsonl")


def load_examples(path: Optional[str] = None) -> list[dict[str, Any]]:
    """Behavior answers that carry features (visual answers are P4's)."""
    path = path or os.environ.get("AQUAWATCH_FEEDBACK") or DEFAULT_PATH
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("label") in L.BEHAVIOR_LABELS and row.get("features") and "correct" in row:
                out.append(row)
    return out


def fires(example: dict[str, Any]) -> bool:
    """Would the rule for this label fire on this fish under the CURRENT thresholds?"""
    f = example["features"]
    if float(f.get("duration_s", 0.0)) < T.MIN_TRACK_DURATION_S:
        return False
    if f.get("depth_zones_valid") is False and example["label"] in T.DEPTH_ZONE_LABELS:
        return False
    return bool(RULES[example["label"]](f)[0])


def agreement(examples, params: Optional[dict[str, float]] = None) -> float:
    """Fraction of answers the rules agree with (fires == user said correct)."""
    if not examples:
        return 1.0
    with A.patched(params or {}):
        return sum(fires(e) == bool(e["correct"]) for e in examples) / len(examples)


def retune(examples, trials: int = 300, out_dir: Optional[str] = A.OUT_DIR) -> dict[str, Any]:
    seed = A.build_dataset(n_jitter=2)
    cands = A.candidates(trials)
    vals = [A._objective(A.score(seed, c)) + agreement(examples, c) for c in cands]
    best = max(range(len(cands)), key=lambda i: (vals[i], -i))
    res = {"n_feedback": len(examples),
           "before": {"params": cands[0], "seed": A.score(seed), "agreement": agreement(examples)},
           "after": {"params": cands[best], "seed": A.score(seed, cands[best]),
                     "agreement": agreement(examples, cands[best])}}
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "suggested_thresholds.json"), "w") as fh:
            json.dump(res, fh, indent=1)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="p3.feedback", description=__doc__.split("\n")[0])
    ap.add_argument("--path", default=None)
    ap.add_argument("--trials", type=int, default=300)
    a = ap.parse_args(argv)
    ex = load_examples(a.path)
    if not ex:
        print("No behavior feedback yet. Mark alerts right/wrong in the app (or POST /feedback), then re-run.")
        return 0
    res = retune(ex, a.trials)
    b, f = res["before"], res["after"]
    print(f"{res['n_feedback']} behavior answers")
    print(f"before: agreement {b['agreement']:.2f}, seed F1 {b['seed']['f1']:.3f}")
    print(f"after:  agreement {f['agreement']:.2f}, seed F1 {f['seed']['f1']:.3f}")
    for k, v in f["params"].items():
        if v != b["params"][k]:
            print(f"  {k}: {b['params'][k]} -> {v}")
    print("Suggestions written to data/p3/suggested_thresholds.json (p3/thresholds.py unchanged).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
