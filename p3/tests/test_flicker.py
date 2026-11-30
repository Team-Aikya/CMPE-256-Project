"""ID-flicker merge in AlertFusion (P3-10)."""
from core.schemas import Box, Clip, Finding, FishTrack, TrackSet
from p3.fusion import AlertFusion

CLIP = Clip(clip_id="flicker", source="empty:", fps=1.0)


def _track(track_id: int, t0: int, t1: int, cx: float, cy: float = 0.5) -> FishTrack:
    return FishTrack(track_id=track_id, boxes=[
        Box(frame_idx=t, t=float(t), x1=cx - 0.02, y1=cy - 0.01, x2=cx + 0.02, y2=cy + 0.01)
        for t in range(t0, t1 + 1)
    ])


def _finding(track_id: int, t0: float, t1: float, label: str = "lethargy") -> Finding:
    return Finding(kind="behavior", label=label, confidence=0.8, t_start=t0, t_end=t1,
                   track_id=track_id, source="p3.behavior")


def _run(tracks, findings):
    return AlertFusion().run(CLIP, TrackSet(clip_id="flicker", tracks=tracks), findings)


def test_split_track_becomes_one_alert() -> None:
    # Track 1 ends at 9 s, track 2 starts 1 s later at the same spot: one fish.
    report = _run([_track(1, 0, 9, 0.40), _track(2, 10, 19, 0.41)],
                  [_finding(1, 0, 9), _finding(2, 10, 19)])
    assert len(report.alerts) == 1
    alert = report.alerts[0]
    assert alert.track_ids == [1, 2]
    assert (alert.t_start, alert.t_end) == (0, 19)
    assert alert.meta["flicker_merged"] is True
    assert len(report.findings) == 2


def test_duplicate_boxes_on_one_fish_merge() -> None:
    report = _run([_track(1, 0, 9, 0.40), _track(2, 0, 9, 0.43)], [_finding(1, 0, 9), _finding(2, 0, 9)])
    assert [a.track_ids for a in report.alerts] == [[1, 2]]


def test_distinct_fish_stay_separate() -> None:
    far = _run([_track(1, 0, 9, 0.2), _track(2, 0, 9, 0.8)], [_finding(1, 0, 9), _finding(2, 0, 9)])
    late = _run([_track(1, 0, 5, 0.4), _track(2, 12, 19, 0.4)], [_finding(1, 0, 5), _finding(2, 12, 19)])
    other_label = _run([_track(1, 0, 9, 0.4), _track(2, 0, 9, 0.41)],
                       [_finding(1, 0, 9), _finding(2, 0, 9, label="isolation")])
    assert len(far.alerts) == 2
    assert len(late.alerts) == 2
    assert len(other_label.alerts) == 2


def test_unknown_track_is_kept_without_crash() -> None:
    report = _run([_track(1, 0, 9, 0.4)], [_finding(1, 0, 9), _finding(99, 0, 9)])
    assert sorted(a.track_ids[0] for a in report.alerts) == [1, 99]
