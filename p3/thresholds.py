"""Centralized P3 thresholds.

All behavior and alert thresholds belong in this module so calibration changes
remain easy to audit. Values are initial starting points for later P3 tasks.
"""

# Minimum duration for a sustained surface-gasping episode, in seconds.
MIN_DURATION_S = 2.0
# Minimum fraction of observed time spent in the surface zone.
TOP_FRACTION = 0.60
# Minimum fraction of observed time spent in the bottom zone.
BOTTOM_FRACTION = 0.70
# Minimum fraction of observed time isolated from the group.
ISOLATION_FRACTION = 0.60
# Minimum number of boxes required for motion features.
MIN_BOXES = 3
# Width of the centered moving-median speed smoother.
SPEED_MEDIAN_WINDOW = 3
# Upper normalized y-coordinate for the surface zone.
ZONE_TOP = 0.20
# Lower normalized y-coordinate for the bottom zone.
ZONE_BOTTOM = 0.80
# Maximum median speed for bottom-sitting, in normalized units per second (seed-calibrated).
SLOW = 0.04
# Absolute median-speed threshold for lethargy.
LETHARGY_ABS = 0.015
# Relative median-speed threshold for lethargy versus the group (seed-calibrated).
LETHARGY_REL = 0.40
# Minimum 90th-percentile speed for erratic swimming.
FAST = 0.30
# Minimum heading-change rate for erratic swimming, in radians per second.
TURNY = 1.00
# Minimum mean nearest-neighbor distance for isolation (seed-calibrated).
ISO_DIST = 0.38
# Feature-margin scale used to turn rule evidence into confidence.
SCORE_MARGIN_SCALE = 0.10
# Minimum confidence required for an alert to be shown.
ALERT_MIN_CONF = 0.35
# Camera views (clip.meta["view"]) where image y is not water depth, so surface/bottom zones are meaningless.
DEPTHLESS_VIEWS = ("top_down",)
# Behavior labels that rely on the depth zones above; never emitted for DEPTHLESS_VIEWS.
DEPTH_ZONE_LABELS = ("surface_gasping", "bottom_sitting")
# Speed quantile used for the "fast" erratic-swimming feature (p90_speed).
FAST_SPEED_QUANTILE = 0.90
# Minimum number of tracks before isolation (distance to the group) is evaluated.
MIN_GROUP_TRACKS = 3
# Highest confidence a rule score can reach below the "extreme margin" cap of 1.0.
MAX_RULE_SCORE = 0.99
# Lowest confidence a fired lethargy finding can carry (keeps fired findings non-zero).
MIN_RULE_SCORE = 0.01
# Minimum number of independent finding sources that must agree to earn the bonus below.
MIN_AGREEING_SOURCES = 2
# Alert-confidence bonus when independent sources agree (capped at 1.0).
AGREEMENT_BONUS = 0.10
# --- Real-clip calibration (P3-10, 2026-11-30, Mixkit healthy side-view clips; see CALIBRATION.md) ---
# Shortest track (seconds) judged at all; shorter tracks are mostly tracker ID fragments.
MIN_TRACK_DURATION_S = 8.0
# Maximum median speed for surface gasping: a gasping fish hangs at the surface, it does not swim past.
GASP_MAX_SPEED = 0.04
# Maximum 90th-percentile speed for bottom_sitting and lethargy: a resting fish never bursts.
SLOW_P90 = 0.10
# Minimum mean absolute heading change per step (rad) for erratic swimming; less frame-rate dependent than rad/s.
# Seed erratic fish: 1.64-1.77 under jitter; healthy fish on clean tracks 0.3-0.7; clutter tracks mostly below 1.5.
ERRATIC_TURN_PER_STEP = 1.50
# ID-flicker merge (P3-10): two tracks are treated as one fish when one starts at most this many seconds after the other ends...
FLICKER_MAX_GAP_S = 2.0
# ...or they overlap in time, and their centres are within this normalized distance (about one fish length).
FLICKER_MAX_DIST = 0.08
