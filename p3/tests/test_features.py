import math

from core.schemas import Box, Clip, FishTrack
from p3.features import track_features


CLIP = Clip(clip_id="features", source="empty:")


def _track(points: list[tuple[float, float, float]]) -> FishTrack:
    return FishTrack(
        track_id=1,
        boxes=[
            Box(
                frame_idx=index,
                t=time,
                x1=cx - 0.02,
                y1=cy - 0.01,
                x2=cx + 0.02,
                y2=cy + 0.01,
            )
            for index, (time, cx, cy) in enumerate(points)
        ],
    )


def test_stationary_track_has_zero_motion() -> None:
    features = track_features(_track([(0.0, 0.4, 0.5), (1.0, 0.4, 0.5), (2.0, 0.4, 0.5)]), CLIP)

    assert features["duration_s"] == 2.0
    assert features["n_boxes"] == 3
    assert features["speed_series"] == [0.0, 0.0]
    assert features["median_speed"] == 0.0
    assert features["p90_speed"] == 0.0
    assert features["heading_change_rate"] == 0.0
    assert features["frac_top"] == 0.0
    assert features["frac_bottom"] == 0.0


def test_straight_line_uses_real_time_gaps() -> None:
    features = track_features(
        _track([(0.0, 0.1, 0.5), (1.0, 0.2, 0.5), (3.0, 0.4, 0.5)]),
        CLIP,
    )

    assert features["duration_s"] == 3.0
    assert all(math.isclose(value, 0.1, abs_tol=1e-6) for value in features["speed_series"])
    assert math.isclose(features["median_speed"], 0.1, abs_tol=1e-6)
    assert math.isclose(features["p90_speed"], 0.1, abs_tol=1e-6)
    assert features["heading_change_rate"] == 0.0


def test_zigzag_track_measures_heading_changes() -> None:
    features = track_features(
        _track([(0.0, 0.1, 0.5), (1.0, 0.2, 0.5), (2.0, 0.1, 0.5), (3.0, 0.2, 0.5)]),
        CLIP,
    )

    assert all(math.isclose(value, 0.1, abs_tol=1e-6) for value in features["speed_series"])
    assert math.isclose(features["heading_change_rate"], 2.0 * math.pi / 3.0, abs_tol=1e-6)


def test_zone_fractions_are_time_weighted() -> None:
    features = track_features(
        _track([(0.0, 0.4, 0.1), (1.0, 0.4, 0.9), (3.0, 0.4, 0.9)]),
        CLIP,
    )

    assert math.isclose(features["frac_top"], 1.0 / 3.0, abs_tol=1e-6)
    assert math.isclose(features["frac_bottom"], 2.0 / 3.0, abs_tol=1e-6)
    assert math.isclose(features["mean_cx"], 0.4, abs_tol=1e-6)
    assert math.isclose(features["mean_cy"], (0.1 + 0.9 + 0.9) / 3.0, abs_tol=1e-6)


def test_short_and_empty_tracks_are_marked_too_short() -> None:
    assert track_features(_track([(0.0, 0.4, 0.5)]), CLIP) == {"too_short": True}
    assert track_features(FishTrack(track_id=1), CLIP) == {"too_short": True}
