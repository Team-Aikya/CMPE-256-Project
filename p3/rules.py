"""Rule-based behavior checks for P3.

Each public rule returns ``(fired, score, evidence, t_start, t_end)``.  The
rules consume the dictionaries produced by :mod:`p3.features`, with a few
optional group fields used by lethargy and isolation.  They do not mutate
their inputs and return a safe negative result for malformed feature data.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from p3 import thresholds as T

RuleResult = tuple[bool, float, dict[str, Any], float, float]


def _number(features: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    """Read a finite numeric feature, falling back for missing/odd values."""
    try:
        value = float(features.get(key, default))
    except (AttributeError, TypeError, ValueError):
        return default
    return value if math.isfinite(value) else default


def _window(features: Mapping[str, Any]) -> tuple[float, float]:
    """Return a non-negative feature time window."""
    start = max(_number(features, "t_start"), 0.0)
    end = _number(features, "t_end", start + max(_number(features, "duration_s"), 0.0))
    return start, max(end, start)


def _margin_score(margin: float, scale: float = T.SCORE_MARGIN_SCALE) -> float:
    """Map a positive threshold margin to a bounded confidence score."""
    if not math.isfinite(margin) or margin <= 0.0:
        return 0.0
    scale = max(abs(float(scale)), 1e-9)
    if margin >= 2.0 * scale:
        return 1.0
    return min(T.MAX_RULE_SCORE, 0.5 + margin / (2.0 * scale))


def _score_all(*margins: tuple[float, float]) -> float:
    """Use the weakest positive margin for conjunction rules."""
    return min((_margin_score(margin, scale) for margin, scale in margins), default=0.0)


def _negative(features: Mapping[str, Any], evidence: dict[str, Any]) -> RuleResult:
    start, end = _window(features)
    return False, 0.0, evidence, start, end


def surface_gasping(features: Mapping[str, Any]) -> RuleResult:
    """Fire when a fish spends enough sustained time near the surface."""
    frac_top = _number(features, "frac_top")
    duration_s = max(_number(features, "duration_s"), _window(features)[1] - _window(features)[0])
    top_duration_s = max(frac_top, 0.0) * duration_s
    median_speed = max(_number(features, "median_speed"), 0.0)
    evidence = {
        "frac_top": frac_top,
        "top_duration_s": top_duration_s,
        "duration_s": duration_s,
        "frac_top_threshold": T.TOP_FRACTION,
        "duration_threshold_s": T.MIN_DURATION_S,
        "median_speed": median_speed,
        "gasp_max_speed": T.GASP_MAX_SPEED,
    }
    fired = (
        frac_top >= T.TOP_FRACTION
        and top_duration_s >= T.MIN_DURATION_S
        and median_speed <= T.GASP_MAX_SPEED
    )
    if not fired:
        return _negative(features, evidence)
    score = _score_all(
        (frac_top - T.TOP_FRACTION, 1.0 - T.TOP_FRACTION),
        (top_duration_s - T.MIN_DURATION_S, T.MIN_DURATION_S),
        (T.GASP_MAX_SPEED - median_speed, T.GASP_MAX_SPEED),
    )
    start, end = _window(features)
    return True, score, evidence, start, end


def bottom_sitting(features: Mapping[str, Any]) -> RuleResult:
    """Fire when a fish is mostly at the bottom and moving slowly."""
    frac_bottom = _number(features, "frac_bottom")
    median_speed = max(_number(features, "median_speed"), 0.0)
    p90_speed = max(_number(features, "p90_speed"), 0.0)
    evidence = {
        "frac_bottom": frac_bottom,
        "median_speed": median_speed,
        "p90_speed": p90_speed,
        "frac_bottom_threshold": T.BOTTOM_FRACTION,
        "slow_threshold": T.SLOW,
        "slow_p90_threshold": T.SLOW_P90,
    }
    fired = frac_bottom >= T.BOTTOM_FRACTION and median_speed <= T.SLOW and p90_speed <= T.SLOW_P90
    if not fired:
        return _negative(features, evidence)
    score = _score_all(
        (frac_bottom - T.BOTTOM_FRACTION, 1.0 - T.BOTTOM_FRACTION),
        (T.SLOW - median_speed, T.SLOW),
        (T.SLOW_P90 - p90_speed, T.SLOW_P90),
    )
    start, end = _window(features)
    return True, score, evidence, start, end


def lethargy(features: Mapping[str, Any], group_median_speed: float | None = None) -> RuleResult:
    """Fire for abnormally slow mid-water movement, excluding bottom sitting."""
    median_speed = max(_number(features, "median_speed"), 0.0)
    if group_median_speed is None:
        group_median_speed = _number(features, "group_median_speed")
    else:
        try:
            group_median_speed = float(group_median_speed)
        except (TypeError, ValueError):
            group_median_speed = 0.0
        if not math.isfinite(group_median_speed):
            group_median_speed = 0.0
    group_median_speed = max(group_median_speed, 0.0)
    relative_threshold = T.LETHARGY_REL * group_median_speed
    p90_speed = max(_number(features, "p90_speed"), 0.0)
    no_bursts = p90_speed <= T.SLOW_P90
    absolute_hit = median_speed <= T.LETHARGY_ABS
    relative_hit = group_median_speed > 0.0 and median_speed <= relative_threshold
    # In a depthless (e.g. top-down) view the surface/bottom zones say nothing,
    # so they must not hide a slow fish from lethargy.
    depth_zones_valid = features.get("depth_zones_valid", True) is not False
    bottom_hit = depth_zones_valid and bottom_sitting(features)[0]
    surface_hit = depth_zones_valid and surface_gasping(features)[0]
    isolation_hit = isolation(features)[0]
    evidence = {
        "median_speed": median_speed,
        "group_median_speed": group_median_speed,
        "absolute_threshold": T.LETHARGY_ABS,
        "relative_threshold": relative_threshold,
        "p90_speed": p90_speed,
        "slow_p90_threshold": T.SLOW_P90,
        "bottom_sitting": bottom_hit,
        "surface_gasping": surface_hit,
        "isolation": isolation_hit,
    }
    if bottom_hit or surface_hit or isolation_hit or not no_bursts or not (absolute_hit or relative_hit):
        return _negative(features, evidence)

    margins: list[tuple[float, float]] = []
    if absolute_hit:
        margins.append((T.LETHARGY_ABS - median_speed, T.LETHARGY_ABS))
    if relative_hit:
        margins.append((relative_threshold - median_speed, max(relative_threshold, T.SCORE_MARGIN_SCALE)))
    start, end = _window(features)
    return True, max(_score_all(*margins), T.MIN_RULE_SCORE), evidence, start, end


def erratic_swimming(features: Mapping[str, Any]) -> RuleResult:
    """Fire for fast movement with frequent heading changes."""
    p90_speed = max(_number(features, "p90_speed"), 0.0)
    heading_change_rate = max(_number(features, "heading_change_rate"), 0.0)
    # Older/hand-built feature dicts may lack the per-step turn; then only the rate is checked.
    has_turn_step = "mean_turn_per_step" in features
    turn_per_step = max(_number(features, "mean_turn_per_step"), 0.0)
    evidence = {
        "p90_speed": p90_speed,
        "heading_change_rate": heading_change_rate,
        "mean_turn_per_step": turn_per_step if has_turn_step else None,
        "fast_threshold": T.FAST,
        "turny_threshold": T.TURNY,
        "turn_per_step_threshold": T.ERRATIC_TURN_PER_STEP,
    }
    turn_step_ok = not has_turn_step or turn_per_step >= T.ERRATIC_TURN_PER_STEP
    fired = p90_speed >= T.FAST and heading_change_rate >= T.TURNY and turn_step_ok
    if not fired:
        return _negative(features, evidence)
    margins = [
        (p90_speed - T.FAST, T.FAST),
        (heading_change_rate - T.TURNY, T.TURNY),
    ]
    if has_turn_step:
        margins.append((turn_per_step - T.ERRATIC_TURN_PER_STEP, T.ERRATIC_TURN_PER_STEP))
    score = _score_all(*margins)
    start, end = _window(features)
    return True, score, evidence, start, end


def isolation(features: Mapping[str, Any], n_tracks: int | None = None) -> RuleResult:
    """Fire when a fish stays far from its group for most observed time."""
    mean_nn_distance = max(_number(features, "mean_nn_distance"), 0.0)
    if n_tracks is None:
        try:
            n_tracks = int(features.get("n_tracks", 0))
        except (AttributeError, TypeError, ValueError):
            n_tracks = 0
    eligible = n_tracks >= T.MIN_GROUP_TRACKS or bool(features.get("isolation_eligible", False))

    fraction_value = features.get("frac_isolated", features.get("isolation_fraction"))
    if fraction_value is None:
        fraction_value = features.get("frac_time_isolated", features.get("isolated_fraction"))
    if fraction_value is None:
        # A mean-only feature is the P3-03 fallback; later callers may provide
        # an observed fraction for the exact sustained-time test.
        fraction_isolated = 1.0 if mean_nn_distance >= T.ISO_DIST else 0.0
    else:
        fraction_isolated = max(_number({"value": fraction_value}, "value"), 0.0)

    evidence = {
        "mean_nn_distance": mean_nn_distance,
        "fraction_isolated": fraction_isolated,
        "n_tracks": n_tracks,
        "distance_threshold": T.ISO_DIST,
        "fraction_threshold": T.ISOLATION_FRACTION,
    }
    fired = (
        eligible
        and mean_nn_distance >= T.ISO_DIST
        and fraction_isolated >= T.ISOLATION_FRACTION
    )
    if not fired:
        return _negative(features, evidence)
    score = _score_all(
        (mean_nn_distance - T.ISO_DIST, T.ISO_DIST),
        (fraction_isolated - T.ISOLATION_FRACTION, 1.0 - T.ISOLATION_FRACTION),
    )
    start, end = _window(features)
    return True, score, evidence, start, end


# Explicit aliases keep the rule names discoverable to the later analyzer.
surface_gasping_rule = surface_gasping
bottom_sitting_rule = bottom_sitting
lethargy_rule = lethargy
erratic_swimming_rule = erratic_swimming
isolation_rule = isolation

RULES = {
    "surface_gasping": surface_gasping,
    "bottom_sitting": bottom_sitting,
    "lethargy": lethargy,
    "erratic_swimming": erratic_swimming,
    "isolation": isolation,
}
