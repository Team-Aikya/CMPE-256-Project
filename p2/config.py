"""Configuration for the P2 perception stage.

All perception thresholds live here so detector/tracker calibration does not
require changing pipeline code.
"""

TARGET_FPS = 5.0
MAX_SIDE = 640

# Minimum number of processed detections required to keep a track.
MIN_TRACK_LEN = 15
# Maximum number of processed-frame steps a track may be missed.
MAX_GAP = 8

# Detector thresholds.  The synthetic fixtures use orange fish on a blue tank
# background; the saliency branch is intentionally conservative for real clips.
MIN_CONTOUR_AREA = 18
MIN_FISH_MAJOR_PX = 18  # at MAX_SIDE; reject persistent tiny tub marks
MIN_FISH_BOX_AREA = 100
MAX_CONTOUR_AREA_FRAC = 0.18
MIN_ASPECT = 0.35
MAX_ASPECT = 8.0
MIN_SATURATION = 55
MIN_VALUE = 45
MAX_DARK_VALUE = 165
MIN_DARK_CONTRAST = 25
MORPH_KERNEL = 3

# Split only unusually large, concave dark contours with two separate dark
# cores. This is deliberately conservative: one core is not evidence of two fish.
SPLIT_MIN_AREA = 300
SPLIT_AREA_RATIO = 1.7
SPLIT_MAX_SOLIDITY = 0.55
SPLIT_DARK_CORE_MAX = 55
SPLIT_CORE_MIN_AREA = 20
SPLIT_BOX_PAD = 2
ORANGE_SPLIT_MIN_ASPECT = 3.0
ORANGE_SPLIT_AREA_RATIO = 1.1
ORANGE_SPLIT_CORE_KERNEL = 7
ORANGE_SPLIT_CORE_AREA_RATIO = 0.15
ORANGE_SPLIT_MIN_CUT_FRAC = 0.30
ORANGE_SPLIT_CONF_MAX = 0.75

# Association thresholds in normalized image coordinates.
MAX_ASSOC_DISTANCE = 0.25
MIN_ASSOC_IOU = 0.03
ASSOC_IOU_WEIGHT = 0.5  # balance overlap with predicted center distance
AMBIGUOUS_AREA_RATIO = 1.8  # merged box must exceed a usual track box
AMBIGUOUS_LOW_CONF_AREA_RATIO = 1.4  # weaker merge detections need less area evidence
AMBIGUOUS_LOW_CONF_MAX = 0.60
AMBIGUOUS_MARGIN = 0.02  # allow small detector error around predicted centers
INTERPOLATED_CONF_SCALE = 0.5  # predicted gap boxes are weaker than detections

# Static-camera side tanks: use a sampled median background only when the
# classical detector is crowded and the image is stable across the clip.
TEMPORAL_BG_SAMPLES = 20
TEMPORAL_STABILITY_DIFF = 25
TEMPORAL_MAX_CHANGED_FRACTION = 0.15
TEMPORAL_MIN_CLASSICAL_BOXES = 10
TEMPORAL_FOREGROUND_DIFF = 35
TEMPORAL_OPEN_KERNEL = 3
TEMPORAL_CLOSE_KERNEL = 15
TEMPORAL_MIN_CONTOUR_AREA = 500
TEMPORAL_REFERENCE_AREA = 640 * 360
TEMPORAL_MAX_BOX_AREA_FRAC = 0.35
TEMPORAL_CONF = 0.80

# Optional locally exported YOLO-Worldv2 fish detector for busy side tanks.
# The ONNX file is kept out of git; see p2/prepare_world_weights.py.
WORLD_MODEL_FILE = "fish_world.onnx"
WORLD_INPUT_SIZE = 640
WORLD_CONF_THRESHOLD = 0.12
WORLD_CROWDED_CONF_THRESHOLD = 0.10
WORLD_CROWDED_CLASSICAL_BOXES = 20
# In crowded tanks with clearly large fish, tiny model proposals are usually
# rocks, reflections, or fin fragments. Small-fish tanks bypass this filter.
WORLD_REFERENCE_CONF = 0.25
WORLD_LARGE_FISH_MEDIAN_AREA = 0.04
WORLD_MIN_RELATIVE_AREA = 0.12
WORLD_NMS_IOU = 0.45
WORLD_MIN_TRACK_LEN = 5
WORLD_MIN_CLASSICAL_BOXES = 10
WORLD_STRONG_SHORT_CONF = 0.40
WORLD_STRONG_SHORT_AREA = 0.04
# Do not invent boxes between distant model observations in a busy tank.
WORLD_MAX_INTERPOLATION_JUMP = 0.12
# In crowded large-fish scenes a foreground fish can cover two predicted
# centers. Keep only large, confident model boxes through the merge guard.
WORLD_STRONG_AMBIGUOUS_CONF = 0.30
WORLD_STRONG_AMBIGUOUS_AREA = 0.08
