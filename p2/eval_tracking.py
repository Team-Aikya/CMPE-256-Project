"""Offline P2 tracking evaluation on the deterministic seed benchmark."""

from __future__ import annotations

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import fixtures
from core.mocks import MockPerception
from core import synth
from p2.perception import Perception


CHECKED_FRAMES = {
    "mixkit_10274": ("temporal_background", "Two boxes cover the visible lionfish; static rocks/coral no longer create a cluster of boxes."),
    "mixkit_10051": ("world_fish_onnx", "Boxes mostly cover fish instead of rock/wood clutter. Several visible fish are still missed or partly boxed."),
    "mixkit_14490": ("world_fish_onnx", "Boxes cover small fish rather than plant leaves."),
    "mixkit_4021": ("world_fish_onnx", "Boxes cover two large fish and a partial fish at the right edge; a small plant patch at bottom left is still falsely boxed."),
}


def _save_checked_frame(clip, tracks, frame_idx=50):
    """Regenerate the visual checks alongside the per-clip tracking summary."""
    import cv2

    frame = next((frame for index, _, frame in clip.iter_frames(1)
                  if index == frame_idx), None)
    if frame is None:
        return None
    height, width = frame.shape[:2]
    for track in tracks.tracks:
        for box in track.boxes:
            if box.frame_idx == frame_idx:
                cv2.rectangle(frame,
                              (int(box.x1 * width), int(box.y1 * height)),
                              (int(box.x2 * width), int(box.y2 * height)),
                              (0, 0, 255), 2)
                break
    name = f"{clip.clip_id}_current_frame{frame_idx}.jpg"
    path = os.path.join(ROOT, "data", "p2", name)
    return name if cv2.imwrite(path, frame) else None


def iou(a, b):
    ix1, iy1 = max(a.x1, b.x1), max(a.y1, b.y1)
    ix2, iy2 = min(a.x2, b.x2), min(a.y2, b.y2)
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    union = a.w * a.h + b.w * b.h - inter
    return inter / union if union else 0.0


def _matches_for_frame(pred_tracks, truth_tracks, frame_idx, threshold=0.3):
    pairs = []
    for pi, track in enumerate(pred_tracks):
        pb = next((b for b in track.boxes if b.frame_idx == frame_idx), None)
        if pb is None:
            continue
        for gi, truth in enumerate(truth_tracks):
            gb = next((b for b in truth.boxes if b.frame_idx == frame_idx), None)
            if gb is not None and iou(pb, gb) >= threshold:
                pairs.append((iou(pb, gb), pi, gi))
    pairs.sort(reverse=True)
    used_pred, used_truth, matched = set(), set(), []
    for overlap, pi, gi in pairs:
        if pi not in used_pred and gi not in used_truth:
            used_pred.add(pi)
            used_truth.add(gi)
            matched.append((pi, gi, overlap))
    return matched


def score_clip(pred, truth, n_frames):
    tp = fp = fn = 0
    assignments = {gi: [] for gi in range(len(truth.tracks))}
    for frame_idx in range(n_frames):
        matched = _matches_for_frame(pred.tracks, truth.tracks, frame_idx)
        tp += len(matched)
        fp += max(0, sum(any(b.frame_idx == frame_idx for b in tr.boxes) for tr in pred.tracks) - len(matched))
        fn += max(0, sum(any(b.frame_idx == frame_idx for b in tr.boxes) for tr in truth.tracks) - len(matched))
        for pi, gi, _ in matched:
            assignments[gi].append((frame_idx, pi))

    id_switches = 0
    fragmentation = 0
    for sequence in assignments.values():
        sequence.sort()
        previous = None
        segments = 0
        for frame_idx, pred_idx in sequence:
            if previous is None or frame_idx > previous[0] + 1:
                segments += 1
            if previous is not None and pred_idx != previous[1] and frame_idx == previous[0] + 1:
                id_switches += 1
            previous = (frame_idx, pred_idx)
        fragmentation += max(0, segments - 1)
    return {"tp": tp, "fp": fp, "fn": fn, "id_switches": id_switches,
            "fragmentation": fragmentation}


def main():
    stage = Perception()
    mock = MockPerception()
    totals = {"tp": 0, "fp": 0, "fn": 0, "id_switches": 0, "fragmentation": 0}
    rows = []
    for clip in fixtures.seed_clips():
        pred = stage.run(clip)
        truth = mock.run(clip)
        scores = score_clip(pred, truth, clip.n_frames)
        totals = {key: totals[key] + value for key, value in scores.items()}
        mean_len = sum(len(track.boxes) for track in pred.tracks) / len(pred.tracks) if pred.tracks else 0.0
        rows.append((clip.clip_id, len(pred.tracks), len(truth.tracks), mean_len, scores))

    # Benchmark the actual 60-second processing path without requiring a real
    # video file. This measures the CPU baseline on deterministic rendered data.
    speed_spec = dict(fixtures.seed_clips()[0].meta["spec"])
    speed_spec["clip_id"] = "p2_speed_60s"
    speed_spec["duration_s"] = 60
    speed_spec["width"], speed_spec["height"] = 640, 480
    speed_clip = synth.clip_from_spec(speed_spec)
    speed_stage = Perception()
    started = time.perf_counter()
    speed_tracks = speed_stage.run(speed_clip)
    wall_s = max(time.perf_counter() - started, 1e-9)
    processed = speed_tracks.meta.get("n_frames_processed", 0)
    video_seconds = speed_clip.duration
    speed_factor = video_seconds / wall_s

    os.makedirs(os.path.join(ROOT, "data", "p2"), exist_ok=True)
    path = os.path.join(ROOT, "data", "p2", "tracking.md")
    precision = totals["tp"] / (totals["tp"] + totals["fp"]) if totals["tp"] + totals["fp"] else 1.0
    recall = totals["tp"] / (totals["tp"] + totals["fn"]) if totals["tp"] + totals["fn"] else 1.0
    lines = ["# P2 tracking evaluation", "", f"- Detection precision: {precision:.3f}", f"- Detection recall: {recall:.3f}",
             f"- Total ID switches: {totals['id_switches']}", f"- Total track fragmentation events: {totals['fragmentation']}",
             f"- 60-second synthetic benchmark: {speed_factor:.2f} video-seconds/wall-second ({processed} sampled frames in {wall_s:.2f}s)",
             "", "| clip | predicted tracks | GT tracks | mean track length | ID switches | fragmentation |", "|---|---:|---:|---:|---:|---:|"]
    lines += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:.1f} | {r[4]['id_switches']} | {r[4]['fragmentation']} |" for r in rows]
    import json
    lines += ["", "## Real clips (unlabeled; counts are not accuracy scores)"]
    checked = []
    for clip in fixtures.real_clips():
        started = time.perf_counter()
        tracks = stage.run(clip)
        elapsed = time.perf_counter() - started
        mean = sum(len(tr.boxes) for tr in tracks.tracks) / max(1, len(tracks.tracks))
        lines.append(f"- {clip.clip_id}: {len(tracks.tracks)} tracks; mean length {mean:.1f} boxes; "
                     f"detector={tracks.meta.get('detector')}; {elapsed:.2f}s; error={tracks.meta.get('error')}")
        with open(os.path.join(ROOT, 'data', 'p2', clip.clip_id + '.json'), 'w') as output:
            json.dump(tracks.to_dict(), output)
        if clip.clip_id in CHECKED_FRAMES:
            name = _save_checked_frame(clip, tracks)
            if name:
                expected, description = CHECKED_FRAMES[clip.clip_id]
                if tracks.meta.get("detector") != expected:
                    description = (f"Detector differs from the hand-checked {expected} run; "
                                   "inspect this image before using the observation below. " + description)
                checked.append(f"- `{name}`: {description}")
        if clip.clip_id == "mixkit_10051":
            name = _save_checked_frame(clip, tracks, 0)
            if name:
                checked.append(f"- `{name}`: Inspect the first-frame fish boxes "
                               "against the nearby rocks and reflections. "
                               "Some visible fish may still have no lasting track.")
            name = _save_checked_frame(clip, tracks, 100)
            if name:
                checked.append(f"- `{name}`: Check the large foreground fish "
                               "and overlapping fish in the crowded tank. "
                               "This frame previously lost the foreground box.")
    if checked:
        lines += ["", "## Hand-checked side-view frames", "", *checked,
                  "", "These are visual checks, not fish-level ground truth. Mixkit clips "
                  "are labeled healthy but have no fish boxes or identity labels."]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

