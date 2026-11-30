from __future__ import annotations

import copy
import random

from core import fixtures
from core.mocks import MockPerception
from core.schemas import Box, FishTrack, TrackSet
from p3.behavior import BehaviorAnalyzer


def _expected_behavior(clip) -> set[tuple[str, int | None]]:
    return {
        (item["label"], item.get("track_id"))
        for item in clip.meta["expected"]["findings"]
        if item["kind"] == "behavior"
    }


def _actual_behavior(clip, tracks: TrackSet) -> set[tuple[str, int | None]]:
    return {(finding.label, finding.track_id) for finding in BehaviorAnalyzer().run(clip, tracks)}


def test_seed_behavior_labels_and_track_ids_match_expected() -> None:
    perception = MockPerception()

    for clip in fixtures.seed_clips():
        assert _actual_behavior(clip, perception.run(clip)) == _expected_behavior(clip), clip.clip_id


def _jitter_and_drop(tracks: TrackSet, rng: random.Random) -> TrackSet:
    updated_tracks: list[FishTrack] = []
    for track in tracks.tracks:
        boxes: list[Box] = []
        for box in track.boxes:
            if rng.random() < 0.10 and len(track.boxes) - len(boxes) > 3:
                continue
            jitter_x = rng.gauss(0.0, 0.004)
            jitter_y = rng.gauss(0.0, 0.004)
            half_w, half_h = box.w / 2.0, box.h / 2.0
            cx = min(max(box.cx + jitter_x, half_w), 1.0 - half_w)
            cy = min(max(box.cy + jitter_y, half_h), 1.0 - half_h)
            boxes.append(Box(
                frame_idx=box.frame_idx,
                t=box.t,
                x1=cx - half_w,
                y1=cy - half_h,
                x2=cx + half_w,
                y2=cy + half_h,
                conf=box.conf,
            ))
        updated_tracks.append(FishTrack(track_id=track.track_id, boxes=boxes, meta=dict(track.meta)))
    return TrackSet(clip_id=tracks.clip_id, tracks=updated_tracks, meta=dict(tracks.meta))


def test_seed_behavior_is_robust_to_seeded_jitter_and_box_drops() -> None:
    perception = MockPerception()
    changed = 0
    for clip in fixtures.seed_clips():
        original = perception.run(clip)
        perturbed = _jitter_and_drop(copy.deepcopy(original), random.Random(20261122 + changed))
        if _actual_behavior(clip, perturbed) == _expected_behavior(clip):
            changed += 1

    assert changed >= 8
