from p2.detector import Detection
from p2.tracker import FishTracker


def test_world_tracker_keeps_large_strong_short_fish_but_drops_weak_clutter():
    tracker = FishTracker(max_gap=2, min_track_len=5,
                          strong_short_conf=.40, strong_short_area=.04)
    for frame in range(4):
        strong = Detection(.10 + .01 * frame, .10, .40 + .01 * frame, .30, .45)
        clutter = Detection(.70, .70, .75, .75, .20)
        tracker.update([strong, clutter], frame, frame * .2)
    tracks = tracker.finish()
    assert len(tracks) == 1
    assert [b.frame_idx for b in tracks[0].boxes] == [0, 1, 2, 3]
    assert tracks[0].boxes[0].x1 == .10


def test_sampled_gap_uses_only_observed_grid():
    tracker = FishTracker(max_gap=2, min_track_len=2)
    det = Detection(.1, .1, .2, .2, .9)
    tracker.update([det], 0, 0.)
    tracker.update([], 6, .2)
    tracker.update([], 12, .4)
    tracker.update([det], 18, .6)
    tracks = tracker.finish()
    assert len(tracks) == 1
    assert [b.frame_idx for b in tracks[0].boxes] == [0, 6, 12, 18]
    assert [b.t for b in tracks[0].boxes] == [0., .2, .4, .6]


def test_crowded_tracker_does_not_invent_boxes_between_distant_observations():
    tracker = FishTracker(max_gap=2, min_track_len=2, max_interpolation_jump=.12)
    tracker.update([Detection(.10, .10, .30, .30, .7)], 0, 0.)
    tracker.update([], 1, .2)
    tracker.update([Detection(.25, .10, .45, .30, .7)], 2, .4)
    tracks = tracker.finish()
    assert len(tracks) == 1
    assert [b.frame_idx for b in tracks[0].boxes] == [0, 2]


def test_world_tracker_keeps_strong_large_box_over_crowded_fish():
    tracker = FishTracker(max_gap=1, min_track_len=1,
                          strong_ambiguous_conf=.30, strong_ambiguous_area=.08)
    for frame in range(2):
        tracker.update([
            Detection(.10, .20, .22, .40, .4),
            Detection(.35, .20, .47, .40, .4),
        ], frame, frame * .2)
    large = Detection(.08, .10, .52, .60, .35)
    tracker.update([large], 2, .4)
    tracks = tracker.finish()
    assert any(any(b.frame_idx == 2 and b.x1 == large.x1 for b in tr.boxes)
               for tr in tracks)


def test_world_tracker_still_rejects_weak_merged_box():
    tracker = FishTracker(max_gap=1, min_track_len=1,
                          strong_ambiguous_conf=.30, strong_ambiguous_area=.08)
    for frame in range(2):
        tracker.update([
            Detection(.10, .20, .22, .40, .4),
            Detection(.35, .20, .47, .40, .4),
        ], frame, frame * .2)
    tracker.update([Detection(.08, .10, .52, .60, .2)], 2, .4)
    assert all(all(b.frame_idx != 2 for b in tr.boxes) for tr in tracker.finish())


def test_tracker_keeps_id_and_interpolates_short_gap():
    tracker = FishTracker(max_gap=2, min_track_len=2)
    tracker.update([Detection(.1, .1, .2, .2, .9)], 0, 0.0)
    tracker.update([], 1, 0.2)
    tracker.update([Detection(.12, .1, .22, .2, .8)], 2, 0.4)
    tracks = tracker.finish()
    assert len(tracks) == 1
    assert tracks[0].track_id == 1
    assert [b.frame_idx for b in tracks[0].boxes] == [0, 1, 2]
    assert tracks[0].boxes[1].conf < tracks[0].boxes[0].conf
    assert tracks[0].boxes[1].conf < tracks[0].boxes[2].conf


def test_two_fish_keep_ids_across_merged_detection():
    tracker = FishTracker(max_gap=8, min_track_len=1)
    for frame in range(17):
        left = .12 + .045 * frame
        right = .88 - .045 * frame
        if 7 <= frame <= 9:
            detections = [Detection(.45, .4, .55, .5, .55)]
        else:
            detections = [
                Detection(left - .03, .4, left + .03, .5, .9),
                Detection(right - .03, .4, right + .03, .5, .9),
            ]
        tracker.update(detections, frame, frame / 5)
    tracks = tracker.finish()
    assert len(tracks) == 2
    assert all(len(track.boxes) == 17 for track in tracks)
    assert tracks[0].boxes[0].cx < tracks[1].boxes[0].cx
    assert tracks[0].boxes[-1].cx > tracks[1].boxes[-1].cx


def test_tracker_drops_short_tracks():
    tracker = FishTracker(max_gap=1, min_track_len=3)
    tracker.update([Detection(.1, .1, .2, .2, .9)], 0, 0.0)
    tracker.update([], 1, 0.2)
    assert tracker.finish() == []


def test_tracker_handles_multiple_fish_with_global_assignment():
    tracker = FishTracker(max_gap=2, min_track_len=3)
    for frame in range(5):
        tracker.update([
            Detection(.10 + frame * .01, .10, .20 + frame * .01, .20, .9),
            Detection(.70 - frame * .01, .70, .80 - frame * .01, .80, .9),
        ], frame, frame / 5)
    tracks = tracker.finish()
    assert len(tracks) == 2
    assert {track.track_id for track in tracks} == {1, 2}
    assert all(len(track.boxes) == 5 for track in tracks)

