import math

from core.schemas import Box, Clip, FishTrack, TrackSet
from p3.features import group_features


CLIP = Clip(clip_id="group", source="empty:", fps=1.0)


def _track(track_id: int, centers: list[tuple[float, float]]) -> FishTrack:
    return FishTrack(
        track_id=track_id,
        boxes=[
            Box(
                frame_idx=frame_idx,
                t=float(frame_idx),
                x1=cx - 0.02,
                y1=cy - 0.01,
                x2=cx + 0.02,
                y2=cy + 0.01,
            )
            for frame_idx, (cx, cy) in enumerate(centers)
        ],
    )


def test_far_fish_has_largest_mean_nearest_neighbor_distance() -> None:
    clustered = [(0.30, 0.30), (0.31, 0.30), (0.30, 0.31), (0.31, 0.31)]
    tracks = TrackSet(
        clip_id=CLIP.clip_id,
        tracks=[
            _track(1, clustered),
            _track(2, [(cx + 0.01, cy) for cx, cy in clustered]),
            _track(3, [(cx, cy + 0.01) for cx, cy in clustered]),
            _track(4, [(cx + 0.01, cy + 0.01) for cx, cy in clustered]),
            _track(5, [(0.80, 0.80)] * len(clustered)),
        ],
    )

    features = group_features(tracks, CLIP)
    distances = {
        track_id: values["mean_nn_distance"]
        for track_id, values in features["per_track"].items()
    }

    assert features["isolation_eligible"] is True
    assert distances[5] == max(distances.values())
    assert distances[5] > distances[1]


def test_group_median_speed_uses_valid_track_medians() -> None:
    tracks = TrackSet(
        clip_id=CLIP.clip_id,
        tracks=[
            _track(1, [(0.10, 0.50), (0.20, 0.50), (0.30, 0.50)]),
            _track(2, [(0.40, 0.50), (0.40, 0.50), (0.40, 0.50)]),
            _track(3, [(0.70, 0.50), (0.70, 0.50)]),
        ],
    )

    features = group_features(tracks, CLIP)

    assert math.isclose(features["median_speed"], 0.05, abs_tol=1e-6)


def test_isolation_is_not_eligible_for_small_groups() -> None:
    tracks = TrackSet(
        clip_id=CLIP.clip_id,
        tracks=[_track(1, [(0.2, 0.2), (0.2, 0.2)]), _track(2, [(0.8, 0.8), (0.8, 0.8)])],
    )

    features = group_features(tracks, CLIP)

    assert features["isolation_eligible"] is False
