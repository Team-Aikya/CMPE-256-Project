"""Top-down clips (clip.meta["view"] == "top_down") must not emit depth-zone behaviors."""
from core.schemas import Box, Clip, FishTrack, TrackSet
from p3 import thresholds as T
from p3.behavior import BehaviorAnalyzer
from p3.rules import lethargy


def _clip(meta: dict) -> Clip:
    return Clip(clip_id="view", source="empty:", fps=1.0, meta=meta)


def _still_track(track_id: int, cx: float, cy: float, n: int = 10) -> FishTrack:
    return FishTrack(
        track_id=track_id,
        boxes=[
            Box(frame_idx=i, t=float(i), x1=cx - 0.02, y1=cy - 0.01, x2=cx + 0.02, y2=cy + 0.01)
            for i in range(n)
        ],
    )


def _labels(meta: dict, tracks: list[FishTrack]) -> set[str]:
    clip = _clip(meta)
    findings = BehaviorAnalyzer().run(clip, TrackSet(clip_id=clip.clip_id, tracks=tracks))
    return {finding.label for finding in findings}


def test_side_view_still_reports_surface_and_bottom() -> None:
    tracks = [_still_track(1, 0.4, 0.1), _still_track(2, 0.6, 0.9)]

    assert {"surface_gasping", "bottom_sitting"} <= _labels({}, tracks)
    assert {"surface_gasping", "bottom_sitting"} <= _labels({"view": "side"}, tracks)


def test_top_down_view_skips_surface_and_bottom() -> None:
    tracks = [_still_track(1, 0.4, 0.1), _still_track(2, 0.6, 0.9)]

    labels = _labels({"view": "top_down"}, tracks)

    assert not labels & set(T.DEPTH_ZONE_LABELS)


def test_top_down_still_fish_is_lethargic_not_hidden_by_zones() -> None:
    # A motionless fish near the image edge is lethargic from above; the
    # bottom/surface zones must not suppress it, because they mean nothing here.
    labels = _labels({"view": "top_down"}, [_still_track(1, 0.5, 0.9)])

    assert labels == {"lethargy"}


def test_top_down_keeps_view_independent_behaviors() -> None:
    zigzag = FishTrack(
        track_id=3,
        boxes=[
            Box(frame_idx=i, t=float(i), x1=cx - 0.02, y1=0.49, x2=cx + 0.02, y2=0.51)
            for i, cx in enumerate([0.2, 0.8, 0.2, 0.8, 0.2, 0.8, 0.2, 0.8, 0.2, 0.8])
        ],
    )
    # Erratic swimming does not need depth zones, so it fires in both views.
    side = _labels({}, [zigzag])
    top = _labels({"view": "top_down"}, [zigzag])

    assert "erratic_swimming" in side
    assert "erratic_swimming" in top


def test_lethargy_rule_ignores_zones_only_when_flagged() -> None:
    base = {"median_speed": 0.0, "frac_bottom": 1.0, "duration_s": 8.0, "t_start": 0.0, "t_end": 7.0}

    assert lethargy(dict(base))[0] is False
    assert lethargy({**base, "depth_zones_valid": False})[0] is True


def test_odd_view_values_do_not_raise() -> None:
    tracks = [_still_track(1, 0.4, 0.1)]

    assert "surface_gasping" in _labels({"view": None}, tracks)
    assert "surface_gasping" in _labels({"view": 3}, tracks)
