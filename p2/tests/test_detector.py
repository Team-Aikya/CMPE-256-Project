import cv2
import numpy as np

from p2.detector import FishDetector


def test_detector_finds_orange_fish_like_blob():
    frame = np.zeros((200, 300, 3), dtype=np.uint8)
    frame[:] = (120, 80, 20)
    cv2.ellipse(frame, (150, 100), (30, 12), 0, 0, 360, (0, 140, 255), -1)
    detections = FishDetector().detect(frame)
    assert detections
    best = max(detections, key=lambda d: d.conf)
    assert best.x1 < 0.5 < best.x2
    assert best.y1 < 0.5 < best.y2


def test_detector_handles_empty_and_tiny_frames():
    detector = FishDetector()
    assert detector.detect(None) == []
    assert detector.detect(np.zeros((1, 1, 3), dtype=np.uint8)) == []


def test_detector_finds_dark_fish_on_light_background():
    frame = np.full((240, 320, 3), 235, dtype=np.uint8)
    cv2.ellipse(frame, (160, 120), (42, 14), 0, 0, 360, (45, 45, 45), -1)
    detections = FishDetector().detect(frame)
    assert detections
    best = max(detections, key=lambda d: d.conf)
    assert best.x1 < 0.5 < best.x2
    assert best.y1 < 0.5 < best.y2


def test_detector_ignores_empty_portrait_tub_across_frames():
    frame = np.full((320, 240, 3), 235, dtype=np.uint8)
    detector = FishDetector()
    for _ in range(20):
        assert detector.detect(frame) == []


def test_detector_splits_concave_cluster_with_two_dark_cores():
    frame = np.full((240, 320, 3), 235, dtype=np.uint8)
    cv2.ellipse(frame, (100, 95), (36, 10), 25, 0, 360, (42, 42, 42), -1)
    cv2.ellipse(frame, (140, 140), (36, 10), -25, 0, 360, (42, 42, 42), -1)
    cv2.line(frame, (113, 100), (152, 138), (105, 105, 105), 4)
    cv2.ellipse(frame, (260, 190), (36, 10), 0, 0, 360, (42, 42, 42), -1)
    cv2.ellipse(frame, (260, 45), (36, 10), 0, 0, 360, (42, 42, 42), -1)
    detections = FishDetector().detect(frame)
    assert len(detections) == 4
    assert sum(d.x1 < 0.55 and d.y1 < 0.7 for d in detections) == 2

