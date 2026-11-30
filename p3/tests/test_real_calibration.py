"""Gates added in P3-10 from healthy Mixkit side-view clips (see p3/CALIBRATION.md)."""
from core.schemas import Box, Clip, FishTrack, TrackSet
from p3 import thresholds as T
from p3.behavior import BehaviorAnalyzer
from p3.features import track_features
from p3.rules import bottom_sitting, erratic_swimming, lethargy, surface_gasping

CLIP = Clip(clip_id="calib", source="empty:", fps=1.0)
BASE = {"duration_s": 10.0, "t_start": 0.0, "t_end": 10.0, "group_median_speed": 0.08, "n_tracks": 5}


def _track(track_id: int, centers: list[tuple[float, float]]) -> FishTrack:
    return FishTrack(track_id=track_id, boxes=[
        Box(frame_idx=i, t=float(i), x1=cx - 0.02, y1=cy - 0.01, x2=cx + 0.02, y2=cy + 0.01)
        for i, (cx, cy) in enumerate(centers)
    ])


def test_fast_fish_near_top_is_not_gasping() -> None:
    gasping = {**BASE, "frac_top": 0.9, "median_speed": 0.01}
    passing = {**BASE, "frac_top": 0.9, "median_speed": 0.25}
    assert surface_gasping(gasping)[0] is True
    assert surface_gasping(passing)[0] is False


def test_bursting_fish_is_not_bottom_sitting_or_lethargic() -> None:
    resting = {**BASE, "frac_bottom": 0.9, "median_speed": 0.01, "p90_speed": 0.02}
    bursting = {**resting, "p90_speed": 0.40}
    assert bottom_sitting(resting)[0] is True
    assert bottom_sitting(bursting)[0] is False

    slow = {**BASE, "median_speed": 0.005, "p90_speed": 0.02}
    assert lethargy(slow)[0] is True
    assert lethargy({**slow, "p90_speed": 0.40})[0] is False


def test_erratic_needs_large_turn_per_step() -> None:
    zigzag = {**BASE, "p90_speed": 0.5, "heading_change_rate": 3.0, "mean_turn_per_step": 3.0}
    wobbly = {**zigzag, "mean_turn_per_step": T.ERRATIC_TURN_PER_STEP - 0.3}
    assert erratic_swimming(zigzag)[0] is True
    assert erratic_swimming(wobbly)[0] is False


def test_mean_turn_per_step_feature() -> None:
    reversing = _track(1, [(0.2, 0.5), (0.8, 0.5), (0.2, 0.5), (0.8, 0.5)])
    straight = _track(2, [(0.1, 0.5), (0.2, 0.5), (0.3, 0.5), (0.4, 0.5)])
    assert abs(track_features(reversing, CLIP)["mean_turn_per_step"] - 3.141592653589793) < 1e-6
    assert track_features(straight, CLIP)["mean_turn_per_step"] == 0.0


def test_track_fragments_are_not_judged() -> None:
    n_short = int(T.MIN_TRACK_DURATION_S)  # spans n_short - 1 seconds, just under the minimum
    short = _track(1, [(0.4, 0.1)] * n_short)
    long = _track(2, [(0.4, 0.1)] * (n_short + 2))
    analyzer = BehaviorAnalyzer()
    assert analyzer.run(CLIP, TrackSet(clip_id="calib", tracks=[short])) == []
    assert {f.label for f in analyzer.run(CLIP, TrackSet(clip_id="calib", tracks=[long]))} == {"surface_gasping"}

