"""P2 perception stage: video frames to normalized fish tracks."""

from __future__ import annotations

from core.interfaces import Perception as PerceptionInterface
from core.schemas import Clip, FishTrack, TrackSet
from p2 import config
from p2.detector import FishDetector
from p2.preprocess import prepare, stride_for
from p2.tracker import FishTracker


class Perception(PerceptionInterface):
    def __init__(self) -> None:
        self.detector = FishDetector()

    def run(self, clip: Clip) -> TrackSet:
        base_meta = {"detector": "classical", "stride": 1, "n_frames_processed": 0}
        try:
            self.detector = FishDetector()  # Background state belongs to one clip.
            stride = stride_for(clip, config.TARGET_FPS)
            base_meta["stride"] = stride
            tracker = FishTracker(max_gap=config.MAX_GAP, min_track_len=config.MIN_TRACK_LEN)
            processed = 0
            for frame_idx, t, frame in clip.iter_frames(stride):
                processed += 1
                small = prepare(frame, config.MAX_SIDE)
                detections = self.detector.detect(small)
                tracker.update(detections, frame_idx, t)
            tracks = tracker.finish()
            normalized: list[FishTrack] = []
            for new_id, track in enumerate(tracks, start=1):
                for box in track.boxes:
                    box.x1 = max(0.0, min(1.0, float(box.x1)))
                    box.y1 = max(0.0, min(1.0, float(box.y1)))
                    box.x2 = max(box.x1, min(1.0, float(box.x2)))
                    box.y2 = max(box.y1, min(1.0, float(box.y2)))
                    box.conf = max(0.0, min(1.0, float(box.conf)))
                normalized.append(FishTrack(new_id, sorted(track.boxes, key=lambda b: b.frame_idx), dict(track.meta)))
            base_meta["n_frames_processed"] = processed
            return TrackSet(clip_id=clip.clip_id, tracks=normalized, meta=base_meta)
        except Exception as exc:
            base_meta["error"] = f"{type(exc).__name__}: {exc}"
            return TrackSet(clip_id=getattr(clip, "clip_id", ""), meta=base_meta)

