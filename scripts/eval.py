"""Evaluation + scorecard (owner: P1, task P1-07). Run: make eval  [REAL=perception,behavior ...]
Seed clips: the SET OF ALERT LABELS per clip is compared with the seed ground truth (track ids are not compared,
because a real tracker invents its own ids).
Real clips: alerts are always listed. Labeled clips are scored: healthy ones by false alarms per minute, others by
time-window overlap when `expected.windows` is given (else by label).
Writes data/scorecard.md and data/scorecard.json, and keeps data/scorecard_history.json so runs in different modes
(all mocks vs REAL=all) end up side by side in one table.
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import fixtures, labels  # noqa: E402
from core.orchestrator import Pipeline  # noqa: E402
from core.registry import STAGES, Registry  # noqa: E402


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 3), round(r, 3), round(f, 3)


def overlaps(a0, a1, b0, b1):
    return a0 <= b1 and b0 <= a1


def score_real_clip(alerts, expected):
    """(tp, fp, fn) for one labeled real clip. With `windows`, an alert is a TP if its label matches a window it
    overlaps in time; a window with no matching alert is an FN. Without windows, labels are compared as sets."""
    windows = expected.get("windows") or []
    if windows:
        tp = fp = 0
        hit = set()
        for a in alerts:
            m = [i for i, w in enumerate(windows)
                 if w["label"] == a.label and overlaps(a.t_start, a.t_end, w["t_start"], w["t_end"])]
            if m:
                tp += 1
                hit.update(m)
            else:
                fp += 1
        return tp, fp, len(windows) - len(hit)
    got, exp = {a.label for a in alerts}, set(expected.get("alert_labels", []))
    return len(got & exp), len(got - exp), len(exp - got)


def false_alarms_per_minute(n_alerts, duration_s):
    return round(n_alerts / (duration_s / 60.0), 2) if duration_s > 0 else 0.0


def stage_speed(clip_seconds, timings):
    """video seconds processed per wall second, per stage."""
    return {s: round(clip_seconds / t, 1) for s, t in timings.items() if t and t > 0}


def mode_key(modes):
    real = [s for s in STAGES if modes.get(s) == "real"]
    return "all mocks" if not real else ("REAL=all" if len(real) == len(STAGES) else "REAL=" + ",".join(real))


def build_scorecard(pipe, seed, real):
    modes = pipe.registry.modes()
    counts = {l: [0, 0, 0] for l in labels.ALL_LABELS}  # tp, fp, fn
    rows, false_alarm_clips, normal_clips, errors = [], 0, 0, 0
    for clip in seed:
        t0 = time.perf_counter()
        rep = pipe.analyze(clip)
        dt_s = time.perf_counter() - t0
        got = {a.label for a in rep.alerts}
        exp = set(clip.meta["expected"]["alert_labels"])
        for l in labels.ALL_LABELS:
            counts[l][0] += l in got and l in exp
            counts[l][1] += l in got and l not in exp
            counts[l][2] += l not in got and l in exp
        if clip.meta["expected"]["normal"]:
            normal_clips += 1
            false_alarm_clips += bool(got)
        errors += len(rep.errors)
        rows.append((clip.clip_id, sorted(exp), sorted(got), round(dt_s, 2), len(rep.errors)))

    real_rows, real_counts = [], [0, 0, 0]
    healthy_alerts, healthy_secs, healthy_n, healthy_clean = 0, 0.0, 0, 0
    stage_t, stage_video_s = {}, 0.0
    for clip in real:
        t0 = time.perf_counter()
        rep = pipe.analyze(clip)
        dt_s = time.perf_counter() - t0
        got = sorted({a.label for a in rep.alerts})
        exp = clip.meta.get("expected")
        if clip.meta.get("labeled") and exp:
            for i, v in enumerate(score_real_clip(rep.alerts, exp)):
                real_counts[i] += v
            if exp.get("normal"):
                healthy_n += 1
                healthy_alerts += len(rep.alerts)
                healthy_secs += clip.duration
                healthy_clean += not rep.alerts
        for s, v in (rep.meta.get("timings_s") or {}).items():
            stage_t[s] = stage_t.get(s, 0.0) + v
        stage_video_s += clip.duration
        errors += len(rep.errors)
        real_rows.append((clip.clip_id, "unlabeled" if not clip.meta.get("labeled") else
                          ("healthy" if exp and exp.get("normal") else sorted(exp["alert_labels"])),
                          got, round(dt_s, 1), round(clip.duration / dt_s, 2) if dt_s else 0, len(rep.errors)))

    tp, fp, fn = (sum(c[i] for c in counts.values()) for i in range(3))
    return {
        "modes": modes, "mode": mode_key(modes),
        "micro_precision_recall_f1": prf(tp, fp, fn),
        "per_label_prf": {l: prf(*c) for l, c in counts.items()},
        "false_alarm_rate_on_normal_clips": (false_alarm_clips / normal_clips) if normal_clips else None,
        "real_clips": [dict(zip(("clip", "expected", "got", "seconds", "video_s_per_wall_s", "errors"), r)) for r in real_rows],
        "real_micro_precision_recall_f1": prf(*real_counts) if any(real_counts) else None,
        "healthy_real": {"clips": healthy_n, "clean_clips": healthy_clean, "alerts": healthy_alerts,
                         "false_alarms_per_min": false_alarms_per_minute(healthy_alerts, healthy_secs)},
        "stage_speed_video_s_per_wall_s": stage_speed(stage_video_s, stage_t),
        "stage_errors": errors,
        "clips": [dict(zip(("clip", "expected", "got", "seconds", "errors"), r)) for r in rows],
    }


def render_md(res, history):
    hr = res["healthy_real"]
    md = [f"# Scorecard\n\nmodes: `{res['modes']}`\n",
          f"**micro P/R/F1 (seed):** {res['micro_precision_recall_f1']}  |  **false-alarm rate (seed normal clips):** "
          f"{res['false_alarm_rate_on_normal_clips']}  |  **stage errors:** {res['stage_errors']}\n",
          "| label | P | R | F1 |", "|---|---|---|---|"]
    md += [f"| {l} | {p} | {r} | {f} |" for l, (p, r, f) in res["per_label_prf"].items()]
    md += ["", "| clip | expected | got | sec | errors |", "|---|---|---|---|---|"]
    md += [f"| {c['clip']} | {', '.join(c['expected']) or '-'} | {', '.join(c['got']) or '-'} | {c['seconds']} | {c['errors']} |"
           for c in res["clips"]]
    if res["real_clips"]:
        md += ["", "## Real clips (unlabeled clips are listed, never scored)",
               f"scored micro P/R/F1 on labeled real clips: {res['real_micro_precision_recall_f1']}",
               f"healthy real clips: {hr['clean_clips']}/{hr['clips']} with no alert, {hr['alerts']} false alarm(s), "
               f"{hr['false_alarms_per_min']} per minute", "",
               "| clip | expected | got | sec | video s / wall s | errors |", "|---|---|---|---|---|---|"]
        md += [f"| {c['clip']} | {c['expected'] if isinstance(c['expected'], str) else (', '.join(c['expected']) or '-')} | "
               f"{', '.join(c['got']) or '-'} | {c['seconds']} | {c['video_s_per_wall_s']} | {c['errors']} |"
               for c in res["real_clips"]]
        md += ["", "Speed per stage (video seconds per wall second): " +
               ", ".join(f"{s} {v}" for s, v in res["stage_speed_video_s_per_wall_s"].items())]
    if len(history) > 1:
        md += ["", "## By mode", "| mode | seed F1 | healthy real clips clean | false alarms / min | stage errors |", "|---|---|---|---|---|"]
        for k, h in history.items():
            md.append(f"| {k} | {h['micro_precision_recall_f1'][2]} | {h['healthy_real']['clean_clips']}/{h['healthy_real']['clips']} | "
                      f"{h['healthy_real']['false_alarms_per_min']} | {h['stage_errors']} |")
    return "\n".join(md) + "\n"


def main():
    pipe = Pipeline(Registry())
    res = build_scorecard(pipe, fixtures.seed_clips(), fixtures.real_clips())
    data = os.path.join(ROOT, "data")
    os.makedirs(data, exist_ok=True)
    hp = os.path.join(data, "scorecard_history.json")
    try:
        history = json.load(open(hp))
    except (OSError, ValueError):
        history = {}
    history[res["mode"]] = res
    json.dump(history, open(hp, "w"), indent=1)
    json.dump(res, open(os.path.join(data, "scorecard.json"), "w"), indent=1)
    md = render_md(res, history)
    open(os.path.join(data, "scorecard.md"), "w").write(md)
    print(md)
    print("wrote data/scorecard.md and data/scorecard.json")


if __name__ == "__main__":
    main()
