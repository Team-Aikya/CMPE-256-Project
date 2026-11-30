import math

from p3 import thresholds as T
from p3.rules import (
    bottom_sitting,
    erratic_swimming,
    isolation,
    lethargy,
    surface_gasping,
)


BASE = {
    "duration_s": 4.0,
    "t_start": 10.0,
    "t_end": 14.0,
    "frac_top": 0.1,
    "frac_bottom": 0.1,
    "median_speed": 0.08,
    "p90_speed": 0.10,
    "heading_change_rate": 0.2,
    "group_median_speed": 0.08,
    "mean_nn_distance": 0.10,
    "frac_isolated": 0.1,
    "n_tracks": 5,
}


def test_surface_gasping_positive_and_negative() -> None:
    positive = {**BASE, "frac_top": 0.8, "median_speed": 0.01}
    negative = {**BASE, "frac_top": 0.5, "median_speed": 0.01}

    fired, score, evidence, start, end = surface_gasping(positive)
    assert fired is True
    assert 0.0 < score <= 1.0
    assert evidence["top_duration_s"] == 3.2
    assert (start, end) == (10.0, 14.0)
    assert surface_gasping(negative)[0] is False


def test_bottom_sitting_positive_and_negative() -> None:
    positive = {**BASE, "frac_bottom": 0.8, "median_speed": 0.01}
    negative = {**BASE, "frac_bottom": 0.8, "median_speed": 0.05}

    assert bottom_sitting(positive)[0] is True
    assert bottom_sitting(negative)[0] is False


def test_lethargy_positive_and_bottom_sitting_exclusion() -> None:
    positive = {**BASE, "median_speed": 0.01}
    bottom = {**positive, "frac_bottom": 0.9}

    assert lethargy(positive)[0] is True
    assert lethargy(bottom)[0] is False


def test_lethargy_relative_threshold_positive_and_negative() -> None:
    relative_positive = {**BASE, "median_speed": 0.03, "group_median_speed": 0.08}
    negative = {**BASE, "median_speed": 0.06, "group_median_speed": 0.08}

    assert lethargy(relative_positive)[0] is True
    assert lethargy(negative)[0] is False


def test_erratic_swimming_positive_and_negative() -> None:
    positive = {**BASE, "p90_speed": 0.4, "heading_change_rate": 1.5}
    negative = {**BASE, "p90_speed": 0.4, "heading_change_rate": 0.5}

    assert erratic_swimming(positive)[0] is True
    assert erratic_swimming(negative)[0] is False


def test_isolation_positive_and_fraction_negative() -> None:
    positive = {**BASE, "mean_nn_distance": 0.4, "frac_isolated": 0.8, "n_tracks": 3}
    negative = {**positive, "frac_isolated": 0.5}

    assert isolation(positive)[0] is True
    assert isolation(negative)[0] is False


def test_isolation_requires_at_least_three_tracks() -> None:
    features = {**BASE, "mean_nn_distance": 0.4, "frac_isolated": 0.8, "n_tracks": 2}

    fired, score, evidence, _, _ = isolation(features)

    assert fired is False
    assert score == 0.0
    assert evidence["n_tracks"] == 2


def test_scores_are_finite_and_bounded() -> None:
    features = {**BASE, "frac_top": 1.0, "frac_bottom": 1.0, "median_speed": 0.0}

    for result in (surface_gasping(features), bottom_sitting(features), lethargy(features)):
        assert math.isfinite(result[1])
        assert 0.0 <= result[1] <= 1.0

    assert T.MIN_DURATION_S > 0.0
