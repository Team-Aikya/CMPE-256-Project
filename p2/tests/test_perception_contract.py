from core import fixtures
from core.schemas import Clip, validate_trackset
from p2.perception import Perception

import cv2
import numpy as np


def test_perception_handles_seed_and_degenerate_clips():
    stage = Perception()
    for clip in fixtures.seed_clips() + [fixtures.empty_clip(), fixtures.missing_file_clip()]:
        output = stage.run(clip)
        assert not validate_trackset(output, clip), clip.clip_id
        assert output.meta["stride"] >= 1
        assert output.meta["n_frames_processed"] >= 0


def test_static_rocks_are_ignored_but_moving_fish_is_tracked(tmp_path):
    background = np.full((240, 320, 3), (50, 30, 20), dtype=np.uint8)
    for cy in range(15, 230, 35):
        for cx in range(15, 310, 35):
            cv2.ellipse(background, (cx, cy), (10, 5), 0, 0, 360,
                        (60, 130, 190), -1)

    for fish_present in (False, True):
        path = tmp_path / ("fish.mp4" if fish_present else "empty.mp4")
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"),
                                 10, (320, 240))
        assert writer.isOpened()
        for frame_idx in range(100):
            frame = background.copy()
            if fish_present:
                cv2.ellipse(frame, (40 + 2 * frame_idx, 120),
                            (18, 8), 0, 0, 360, (210, 210, 210), -1)
            writer.write(frame)
        writer.release()
        clip = Clip(path.stem, str(path), 10, 320, 240, 100,
                    {"view": "side"})
        tracks = Perception().run(clip)
        assert not validate_trackset(tracks, clip)
        assert len(tracks.tracks) == (1 if fish_present else 0)
        if fish_present:
            assert tracks.meta["detector"] == "temporal_background"

