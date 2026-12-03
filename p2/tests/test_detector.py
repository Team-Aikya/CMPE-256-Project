import cv2
import numpy as np

from p2.detector import FishDetector, WorldFishDetector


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


def test_detector_keeps_touching_orange_fish_separate():
    frame = np.full((240, 400, 3), (130, 65, 15), dtype=np.uint8)
    for cx, cy in ((110, 95), (154, 95), (90, 175), (300, 175)):
        cv2.ellipse(frame, (cx, cy), (22, 9), 0, 0, 360,
                    (0, 140, 255), -1)
    detections = FishDetector().detect(frame)
    upper = [d for d in detections if d.y2 < 0.5]
    assert len(detections) == 4
    assert len(upper) == 2
    assert upper[0].x2 <= upper[1].x1 or upper[1].x2 <= upper[0].x1


def test_world_detector_confidence_filters_weak_static_proposals(monkeypatch):
    class FakeNet:
        def setInput(self, blob):
            pass

        def forward(self):
            # Fish-only ONNX layout: [batch, cx/cy/w/h/conf, candidates].
            return np.array([[[100, 400], [100, 400], [60, 60],
                              [30, 30], [0.11, 0.35]]], dtype=np.float32)

    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda _: FakeNet())
    frame = np.zeros((640, 640, 3), dtype=np.uint8)
    assert len(WorldFishDetector("unused.onnx", 0.10).detect(frame)) == 2
    assert len(WorldFishDetector("unused.onnx", 0.12).detect(frame)) == 1


def test_world_detector_rejects_tiny_clutter_only_beside_large_fish(monkeypatch):
    class FakeNet:
        def __init__(self, large_width):
            self.large_width = large_width

        def setInput(self, blob):
            pass

        def forward(self):
            width = self.large_width
            return np.array([[[150, 450, 300], [150, 450, 300],
                              [width, width, 20], [width, width, 20],
                              [0.4, 0.35, 0.2]]], dtype=np.float32)

    frame = np.zeros((640, 640, 3), dtype=np.uint8)
    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda _: FakeNet(180))
    assert len(WorldFishDetector("unused.onnx", 0.1).detect(frame)) == 3
    assert len(WorldFishDetector("unused.onnx", 0.1, True).detect(frame)) == 2

    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda _: FakeNet(40))
    assert len(WorldFishDetector("unused.onnx", 0.1, True).detect(frame)) == 3

