"""Classical fish detector used as the P2 offline baseline."""

from __future__ import annotations

from typing import NamedTuple, Any
from statistics import median

from p2 import config


class Detection(NamedTuple):
    x1: float
    y1: float
    x2: float
    y2: float
    conf: float


class FishDetector:
    """Detect fish using color/darkness saliency with motion fallback.

    Color and dark-on-light saliency keep stationary fish from disappearing
    into a background model. MOG2 is used only when neither saliency path finds
    a region, avoiding the foreground trails that otherwise fragment fish.
    """

    def __init__(self, preserve_orange_gaps: bool = True) -> None:
        self._bg = None
        self._seen_frame = False
        self.preserve_orange_gaps = preserve_orange_gaps

    @staticmethod
    def _clamp_detection(x1: int, y1: int, x2: int, y2: int, w: int, h: int, conf: float) -> Detection:
        x1, x2 = sorted((max(0, x1), min(w, x2)))
        y1, y2 = sorted((max(0, y1), min(h, y2)))
        return Detection(x1 / w, y1 / h, x2 / w, y2 / h, max(0.0, min(1.0, float(conf))))

    def _split_dark_cluster(self, contour: Any, gray: Any, typical_area: float,
                            conf: float) -> list[Detection]:
        """Split a merged contour only when two distinct dark fish cores exist."""
        import cv2
        import numpy as np

        area = float(cv2.contourArea(contour))
        if area < max(config.SPLIT_MIN_AREA, typical_area * config.SPLIT_AREA_RATIO):
            return []
        hull_area = float(cv2.contourArea(cv2.convexHull(contour)))
        if hull_area <= 0 or area / hull_area > config.SPLIT_MAX_SOLIDITY:
            return []
        x, y, bw, bh = cv2.boundingRect(contour)
        roi_mask = np.zeros((bh, bw), dtype=np.uint8)
        cv2.drawContours(roi_mask, [contour], -1, 255, -1, offset=(-x, -y))
        core = np.where((roi_mask > 0) &
                        (gray[y:y + bh, x:x + bw] <= config.SPLIT_DARK_CORE_MAX),
                        255, 0).astype(np.uint8)
        _, _, stats, _ = cv2.connectedComponentsWithStats(core)
        parts = [s for s in stats[1:] if s[cv2.CC_STAT_AREA] >= config.SPLIT_CORE_MIN_AREA]
        if len(parts) != 2:
            return []
        h, w = gray.shape
        detections: list[Detection] = []
        for sx, sy, sw, sh, _ in parts:
            pad = config.SPLIT_BOX_PAD
            x1, y1 = max(x, x + int(sx) - pad), max(y, y + int(sy) - pad)
            x2 = min(x + bw, x + int(sx + sw) + pad)
            y2 = min(y + bh, y + int(sy + sh) + pad)
            if (max(x2 - x1, y2 - y1) < config.MIN_FISH_MAJOR_PX or
                    (x2 - x1) * (y2 - y1) < config.MIN_FISH_BOX_AREA):
                return []
            detections.append(self._clamp_detection(x1, y1, x2, y2, w, h,
                                                      min(conf, 0.60)))
        return detections

    def _split_orange_cluster(self, contour: Any, orange: Any, typical_area: float,
                              conf: float) -> list[Detection]:
        """Separate two touching orange bodies when erosion reveals two cores."""
        import cv2
        import numpy as np

        x, y, bw, bh = cv2.boundingRect(contour)
        if (bw / max(bh, 1) < config.ORANGE_SPLIT_MIN_ASPECT or
                cv2.contourArea(contour) < config.ORANGE_SPLIT_AREA_RATIO * typical_area):
            return []
        core = cv2.erode(orange[y:y + bh, x:x + bw],
                         cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                                   (config.ORANGE_SPLIT_CORE_KERNEL,
                                                    config.ORANGE_SPLIT_CORE_KERNEL)))
        _, _, stats, centers = cv2.connectedComponentsWithStats(core)
        parts = [i for i in range(1, len(stats))
                 if stats[i, cv2.CC_STAT_AREA] >=
                 config.ORANGE_SPLIT_CORE_AREA_RATIO * cv2.contourArea(contour)]
        if len(parts) != 2:
            return []
        left, right = sorted(parts, key=lambda i: centers[i][0])
        cut = int((centers[left][0] + centers[right][0]) / 2)
        if (cut < bw * config.ORANGE_SPLIT_MIN_CUT_FRAC or
                cut > bw * (1 - config.ORANGE_SPLIT_MIN_CUT_FRAC)):
            return []
        h, w = orange.shape
        out = []
        for start, end in ((0, cut), (cut, bw)):
            section = orange[y:y + bh, x + start:x + end]
            ys, xs = np.nonzero(section)
            if not len(xs):
                return []
            x1, x2 = x + start + int(xs.min()), x + start + int(xs.max()) + 1
            y1, y2 = y + int(ys.min()), y + int(ys.max()) + 1
            if max(x2 - x1, y2 - y1) < config.MIN_FISH_MAJOR_PX:
                return []
            out.append(self._clamp_detection(x1, y1, x2, y2, w, h,
                                              min(conf, config.ORANGE_SPLIT_CONF_MAX)))
        return out

    def detect(self, frame: Any) -> list[Detection]:
        try:
            import cv2
            import numpy as np

            if frame is None or getattr(frame, "ndim", 0) != 3:
                return []
            h, w = frame.shape[:2]
            if h < 2 or w < 2:
                return []

            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            # Aquarium fish in the seed clips are orange. Include red/orange
            # hues while requiring saturation so blue/green backgrounds drop out.
            orange = cv2.inRange(hsv, np.array([0, config.MIN_SATURATION, config.MIN_VALUE], np.uint8),
                                 np.array([35, 255, 255], np.uint8))
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # FHA-MTT clips are dark fish in a pale tub, unlike the orange
            # synthetic cartoons. Use local contrast so a dark corner/shadow
            # does not become a full-frame foreground object.
            background = cv2.GaussianBlur(gray, (0, 0), 9)
            dark_contrast = background.astype(np.int16) - gray.astype(np.int16)
            dark_mask = np.where(
                (gray <= config.MAX_DARK_VALUE) & (dark_contrast >= config.MIN_DARK_CONTRAST),
                255, 0).astype(np.uint8)
            color_mask = cv2.bitwise_or(orange, dark_mask)

            if self._bg is None:
                self._bg = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=32, detectShadows=False)
            fg = self._bg.apply(frame, learningRate=0.002)
            # MOG2 marks the complete first frame as foreground while it is
            # initializing. Use only color saliency for that frame.
            motion_mask = (cv2.threshold(fg, 180, 255, cv2.THRESH_BINARY)[1]
                           if self._seen_frame else np.zeros_like(fg))
            self._seen_frame = True
            # Do not union motion blindly: moving fish leave a foreground
            # trail, which can fragment one fish into several false detections.
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (config.MORPH_KERNEL, config.MORPH_KERNEL))
            if cv2.countNonZero(color_mask) >= config.MIN_CONTOUR_AREA and self.preserve_orange_gaps:
                # Closing joins adjacent orange fish even when their bodies
                # are separate. Keep those contours apart; dark fish still
                # need closing to reconnect broken silhouettes.
                orange_clean = cv2.morphologyEx(orange, cv2.MORPH_OPEN, kernel)
                dark_clean = cv2.morphologyEx(dark_mask, cv2.MORPH_OPEN, kernel)
                dark_clean = cv2.morphologyEx(dark_clean, cv2.MORPH_CLOSE, kernel, iterations=2)
                mask = cv2.bitwise_or(orange_clean, dark_clean)
            else:
                mask = color_mask if cv2.countNonZero(color_mask) >= config.MIN_CONTOUR_AREA else motion_mask
                mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            out: list[Detection] = []
            max_area = h * w * config.MAX_CONTOUR_AREA_FRAC
            fish_areas = [float(cv2.contourArea(c)) for c in contours
                          if cv2.contourArea(c) >= config.MIN_FISH_BOX_AREA and
                          max(cv2.boundingRect(c)[2:]) >= config.MIN_FISH_MAJOR_PX]
            typical_area = float(np.median(fish_areas)) if fish_areas else 0.0
            for contour in contours:
                area = float(cv2.contourArea(contour))
                if area < config.MIN_CONTOUR_AREA or area > max_area:
                    continue
                x, y, bw, bh = cv2.boundingRect(contour)
                if bw < 2 or bh < 2:
                    continue
                if max(bw, bh) < config.MIN_FISH_MAJOR_PX or bw * bh < config.MIN_FISH_BOX_AREA:
                    continue
                aspect = bw / float(max(bh, 1))
                if not (config.MIN_ASPECT <= aspect <= config.MAX_ASPECT):
                    continue
                roi = hsv[y:y + bh, x:x + bw]
                sat_ratio = float((roi[:, :, 1] >= config.MIN_SATURATION).mean()) if roi.size else 0.0
                conf = min(0.99, 0.35 + 0.45 * sat_ratio + 0.20 * min(area / max(config.MIN_CONTOUR_AREA * 20, 1), 1.0))
                split = (self._split_orange_cluster(contour, orange, typical_area, conf)
                         if self.preserve_orange_gaps else [])
                if not split:
                    split = self._split_dark_cluster(contour, gray, typical_area, conf)
                if split:
                    out.extend(split)
                    continue
                out.append(self._clamp_detection(x, y, x + bw, y + bh, w, h, conf))

            # Remove nested/duplicate detections from the OR mask.
            out.sort(key=lambda d: d.conf, reverse=True)
            kept: list[Detection] = []
            for det in out:
                if all(self._iou(det, prior) < 0.65 for prior in kept):
                    kept.append(det)
            return kept
        except Exception:
            return []

    @staticmethod
    def _iou(a: Detection, b: Detection) -> float:
        ix1, iy1 = max(a.x1, b.x1), max(a.y1, b.y1)
        ix2, iy2 = min(a.x2, b.x2), min(a.y2, b.y2)
        inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        aa = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
        ab = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
        return inter / (aa + ab - inter) if aa + ab - inter > 0 else 0.0


class TemporalFishDetector:
    """Foreground detector for crowded side tanks with a stable camera."""

    def __init__(self, background: Any) -> None:
        self.background = background

    def detect(self, frame: Any) -> list[Detection]:
        try:
            import cv2
            import numpy as np

            if frame is None or getattr(frame, 'shape', None) != self.background.shape:
                return []
            h, w = frame.shape[:2]
            diff = np.max(cv2.absdiff(frame, self.background), axis=2)
            mask = np.where(diff >= config.TEMPORAL_FOREGROUND_DIFF,
                            255, 0).astype(np.uint8)
            opened = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                                (config.TEMPORAL_OPEN_KERNEL,
                                                 config.TEMPORAL_OPEN_KERNEL))
            closed = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                                (config.TEMPORAL_CLOSE_KERNEL,
                                                 config.TEMPORAL_CLOSE_KERNEL))
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, opened)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, closed)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            out = []
            for contour in contours:
                min_area = (config.TEMPORAL_MIN_CONTOUR_AREA * w * h /
                            config.TEMPORAL_REFERENCE_AREA)
                if cv2.contourArea(contour) < min_area:
                    continue
                x, y, bw, bh = cv2.boundingRect(contour)
                if (bw * bh > config.TEMPORAL_MAX_BOX_AREA_FRAC * w * h or
                        max(bw, bh) < config.MIN_FISH_MAJOR_PX):
                    continue
                out.append(Detection(x / w, y / h, (x + bw) / w,
                                     (y + bh) / h, config.TEMPORAL_CONF))
            return out
        except Exception:
            return []


class WorldFishDetector:
    """ONNX fish-only detector; model loading is optional and local."""

    def __init__(self, model_path: str, conf_threshold: float = config.WORLD_CONF_THRESHOLD,
                 filter_small_clutter: bool = False) -> None:
        import cv2

        self.net = cv2.dnn.readNetFromONNX(model_path)
        self.conf_threshold = conf_threshold
        self.filter_small_clutter = filter_small_clutter

    def detect(self, frame: Any) -> list[Detection]:
        try:
            import cv2

            if frame is None or getattr(frame, "ndim", 0) != 3:
                return []
            h, w = frame.shape[:2]
            if h < 2 or w < 2:
                return []
            size = config.WORLD_INPUT_SIZE
            scale = min(size / w, size / h)
            resized_w, resized_h = round(w * scale), round(h * scale)
            resized = cv2.resize(frame, (resized_w, resized_h))
            left = (size - resized_w) // 2
            top = (size - resized_h) // 2
            padded = cv2.copyMakeBorder(
                resized, top, size - resized_h - top,
                left, size - resized_w - left,
                cv2.BORDER_CONSTANT, value=(114, 114, 114))
            self.net.setInput(cv2.dnn.blobFromImage(
                padded, 1 / 255, (size, size), swapRB=True))
            output = self.net.forward()
            # Exported fish-only YOLO-Worldv2: [batch, cx/cy/w/h/conf, candidates].
            predictions = output[0].T
            selected = predictions[predictions[:, 4] >= self.conf_threshold]
            boxes = [[int(cx - bw / 2), int(cy - bh / 2), int(bw), int(bh)]
                     for cx, cy, bw, bh, _ in selected]
            kept = cv2.dnn.NMSBoxes(boxes, selected[:, 4].tolist(),
                                    self.conf_threshold, config.WORLD_NMS_IOU)
            out = []
            for index in kept:
                x, y, bw, bh = boxes[int(index)]
                x1 = max(0.0, (x - left) / scale)
                y1 = max(0.0, (y - top) / scale)
                x2 = min(float(w), (x + bw - left) / scale)
                y2 = min(float(h), (y + bh - top) / scale)
                if x2 <= x1 or y2 <= y1:
                    continue
                out.append(Detection(x1 / w, y1 / h, x2 / w, y2 / h,
                                     float(selected[int(index), 4])))
            if self.filter_small_clutter:
                reference_areas = [(d.x2 - d.x1) * (d.y2 - d.y1) for d in out
                                   if d.conf >= config.WORLD_REFERENCE_CONF]
                if reference_areas:
                    typical_area = median(reference_areas)
                    if typical_area >= config.WORLD_LARGE_FISH_MEDIAN_AREA:
                        minimum_area = config.WORLD_MIN_RELATIVE_AREA * typical_area
                        out = [d for d in out if (d.x2 - d.x1) * (d.y2 - d.y1)
                               >= minimum_area]
            return out
        except Exception:
            return []

