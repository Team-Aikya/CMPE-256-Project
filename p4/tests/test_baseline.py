"""P4-03 offline baseline classifier tests."""
import numpy as np

from core import fixtures, video
from core.labels import VISUAL_LABELS
from core.mocks import MockPerception
from p4.baseline import BaselineClassifier


def test_baseline_edge_crops_return_zeros():
    clf = BaselineClassifier()
    edge_cases = [
        None,
        np.zeros((1, 1, 3), dtype=np.uint8),
        np.zeros((20, 20, 3), dtype=np.uint8),
        np.full((24, 48, 3), 128, dtype=np.uint8),
        np.zeros((0, 0, 3), dtype=np.uint8),
    ]
    for crop in edge_cases:
        out = clf.predict(crop)
        assert set(out.keys()) == set(VISUAL_LABELS)
        assert "healthy" not in out
        assert all(v == 0.0 for v in out.values())


def test_baseline_accuracy_on_seed_crops():
    """Acceptance (P4-03): each visual seed label scores > 0.5 on affected fish
    and < 0.3 on healthy fish for at least 80% of crops."""
    clf = BaselineClassifier()
    perc = MockPerception()
    seed_by_id = {c.clip_id: c for c in fixtures.seed_clips()}

    target_clips = ["normal_baseline", "ich_white_spots", "fin_damage", "fungus_patch", "mixed_sick_fish"]
    pos_hits = {lbl: 0 for lbl in VISUAL_LABELS}
    pos_total = {lbl: 0 for lbl in VISUAL_LABELS}
    neg_hits = {lbl: 0 for lbl in VISUAL_LABELS}
    neg_total = {lbl: 0 for lbl in VISUAL_LABELS}

    for cid in target_clips:
        clip = seed_by_id[cid]
        tracks = perc.run(clip)
        gt_visual: dict[int, set[str]] = {}
        for f in clip.meta["spec"]["fish"]:
            gt_visual[int(f["id"])] = set(f.get("visual", []))

        boxes_by_frame: dict[int, list[tuple[int, object]]] = {}
        for tr in tracks.tracks:
            for b in tr.boxes[::6]:  # 10 frames per track
                boxes_by_frame.setdefault(b.frame_idx, []).append((tr.track_id, b))

        for frame_idx, _, frame in clip.iter_frames(stride=6):
            for tid, box in boxes_by_frame.get(frame_idx, []):
                crop = video.crop_box(frame, box, pad=0.1)
                probs = clf.predict(crop)
                assert set(probs.keys()) == set(VISUAL_LABELS)
                fish_labels = gt_visual[tid]
                for lbl in VISUAL_LABELS:
                    p = probs[lbl]
                    assert 0.0 <= p <= 1.0
                    if lbl in fish_labels:
                        pos_total[lbl] += 1
                        if p > 0.5:
                            pos_hits[lbl] += 1
                    else:
                        neg_total[lbl] += 1
                        if p < 0.3:
                            neg_hits[lbl] += 1

    for lbl in VISUAL_LABELS:
        pos_acc = pos_hits[lbl] / pos_total[lbl]
        neg_acc = neg_hits[lbl] / neg_total[lbl]
        assert pos_acc >= 0.80, f"{lbl} positive crop accuracy {pos_acc:.2%} < 80%"
        assert neg_acc >= 0.80, f"{lbl} negative crop accuracy {neg_acc:.2%} < 80%"

