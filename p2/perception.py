"""P2 perception stage: video frames to normalized fish tracks."""

from __future__ import annotations

import math
from pathlib import Path

from core.interfaces import Perception as PerceptionInterface
from core.schemas import Clip, FishTrack, TrackSet
from p2 import config
from p2.detector import FishDetector, TemporalFishDetector, WorldFishDetector
from p2.preprocess import prepare, stride_for
from p2.tracker import FishTracker


class Perception(PerceptionInterface):
    def __init__(self) -> None:
        self.detector = FishDetector()

    def run(self, clip: Clip) -> TrackSet:
        base_meta = {"detector": "classical", "stride": 1, "n_frames_processed": 0}
        try:
            side_view = getattr(clip, 'meta', {}).get('view') == 'side'
            crowded_world = False
            # Background state belongs to one clip. The split calibrated on
            # orange seed fish increases fragments in textured side tanks.
            self.detector = FishDetector(preserve_orange_gaps=not side_view)
            if side_view:
                temporal, classical_count = self._stable_side_detector(clip)
                if temporal is not None:
                    self.detector = temporal
                    base_meta['detector'] = 'temporal_background'
                elif classical_count >= config.WORLD_MIN_CLASSICAL_BOXES:
                    model_path = Path(__file__).parent / 'weights' / config.WORLD_MODEL_FILE
                    if model_path.is_file():
                        try:
                            crowded = classical_count >= config.WORLD_CROWDED_CLASSICAL_BOXES
                            confidence = (config.WORLD_CROWDED_CONF_THRESHOLD
                                          if crowded
                                          else config.WORLD_CONF_THRESHOLD)
                            self.detector = WorldFishDetector(str(model_path), confidence,
                                                              filter_small_clutter=crowded)
                            crowded_world = crowded
                            base_meta['detector'] = 'world_fish_onnx'
                        except Exception:
                            pass  # Keep the offline classical fallback usable.
            stride = stride_for(clip, config.TARGET_FPS)
            base_meta["stride"] = stride
            min_track_len = (config.WORLD_MIN_TRACK_LEN
                             if base_meta['detector'] == 'world_fish_onnx'
                             else config.MIN_TRACK_LEN)
            tracker = FishTracker(
                max_gap=config.MAX_GAP, min_track_len=min_track_len,
                strong_short_conf=(config.WORLD_STRONG_SHORT_CONF if crowded_world else None),
                strong_short_area=config.WORLD_STRONG_SHORT_AREA,
                max_interpolation_jump=(config.WORLD_MAX_INTERPOLATION_JUMP
                                        if crowded_world else None),
                strong_ambiguous_conf=(config.WORLD_STRONG_AMBIGUOUS_CONF
                                       if crowded_world else None),
                strong_ambiguous_area=config.WORLD_STRONG_AMBIGUOUS_AREA)
            processed = 0
            for frame_idx, t, frame in clip.iter_frames(stride):
                processed += 1
                small = prepare(frame, config.MAX_SIDE)
                detections = self.detector.detect(small)
                tracker.update(detections, frame_idx, t)
            tracks = tracker.finish()
            for track in tracks:
                track.meta['detector'] = base_meta['detector']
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

    @staticmethod
    def _stable_side_detector(clip: Clip) -> tuple[TemporalFishDetector | None, int]:
        """Select median foreground and report classical proposal density."""
        try:
            import cv2
            import numpy as np

            step = max(1, math.ceil(clip.n_frames / config.TEMPORAL_BG_SAMPLES))
            samples = [prepare(frame, config.MAX_SIDE)
                       for _, _, frame in clip.iter_frames(step)]
            if len(samples) < 3 or any(frame.shape != samples[0].shape for frame in samples):
                return None, 0
            background = np.median(np.stack(samples), axis=0).astype(np.uint8)
            middle = samples[len(samples) // 2]
            classical = FishDetector(preserve_orange_gaps=False)
            proposal_count = len(classical.detect(middle))
            if proposal_count < config.TEMPORAL_MIN_CLASSICAL_BOXES:
                return None, proposal_count
            changed = np.max(cv2.absdiff(middle, background), axis=2)
            if float(np.mean(changed >= config.TEMPORAL_STABILITY_DIFF)) > \
                    config.TEMPORAL_MAX_CHANGED_FRACTION:
                return None, proposal_count
            return TemporalFishDetector(background), proposal_count
        except Exception:
            return None, 0

