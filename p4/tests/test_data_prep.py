"""Unit tests for P4-02 dataset preparation (p4/data_prep.py)."""
from pathlib import Path

import cv2
import numpy as np

from p4.data_prep import main, prepare_dataset


def _make_distinct_img(seed: int, h: int = 120, w: int = 160) -> np.ndarray:
    rng = np.random.RandomState(seed)
    img = rng.randint(0, 255, size=(h, w, 3), dtype=np.uint8)
    # Add distinct low-frequency block pattern so perceptual dHash is unique per seed
    for r in range(4):
        for c in range(4):
            val = int(rng.randint(0, 255))
            img[r * (h // 4) : (r + 1) * (h // 4), c * (w // 4) : (c + 1) * (w // 4)] = val
    return img


def test_missing_source_dir_exits_zero(tmp_path, capsys):
    rc = main(["--src", str(tmp_path / "does_not_exist"), "--out", str(tmp_path / "out")])
    assert rc == 0
    captured = capsys.readouterr()
    assert "missing" in captured.out.lower()


def test_prepare_classification_yolo_dedupe_and_determinism(tmp_path):
    src = tmp_path / "raw"
    # 1) Classification-format dataset
    cls_ds = src / "rf_sample"
    for idx, folder in enumerate(["healthy", "ich", "fin rot", "saprolegnia"]):
        d = cls_ds / "train" / folder
        d.mkdir(parents=True)
        for k in range(5):
            img = _make_distinct_img(seed=100 * idx + k, h=140, w=280)
            cv2.imwrite(str(d / f"img_{k}.jpg"), img)

    # Add an exact duplicate AND a horizontal flip into a second dataset (both must be deduped!)
    dup_dir = src / "rf_dup" / "ich"
    dup_dir.mkdir(parents=True)
    dup_img = _make_distinct_img(seed=100 * 1 + 0, h=140, w=280)
    cv2.imwrite(str(dup_dir / "dup.jpg"), dup_img)
    cv2.imwrite(str(dup_dir / "dup_flip.jpg"), cv2.flip(dup_img, 1))

    # Add a tiny image (< 64px) and an unreadable corrupt file (must be skipped!)
    cv2.imwrite(str(dup_dir / "tiny.jpg"), np.zeros((32, 32, 3), dtype=np.uint8))
    (dup_dir / "corrupt.jpg").write_bytes(b"not an image")

    # 2) YOLO detection-format dataset with enclosing fish box + part box
    yolo_ds = src / "rf_fin_rot"
    (yolo_ds / "train" / "images").mkdir(parents=True)
    (yolo_ds / "train" / "labels").mkdir(parents=True)
    (yolo_ds / "data.yaml").write_text("names: ['fin rot', 'unknown_disease', 'fish']\n", encoding="utf-8")
    y_img = _make_distinct_img(seed=999, h=300, w=400)
    cv2.imwrite(str(yolo_ds / "train" / "images" / "frame1.jpg"), y_img)
    (yolo_ds / "train" / "labels" / "frame1.txt").write_text(
        "2 0.5 0.5 0.6 0.5\n0 0.3 0.5 0.1 0.1\n1 0.2 0.2 0.3 0.3\n", encoding="utf-8"
    )

    # 3) YOLO OBB / polygon-format dataset (9 tokens per line)
    obb_ds = src / "rf_disease_weshn"
    (obb_ds / "train" / "images").mkdir(parents=True)
    (obb_ds / "train" / "labels").mkdir(parents=True)
    (obb_ds / "data.yaml").write_text("names:\n  0: fin rot\n  1: healthy\n  2: white dot\n", encoding="utf-8")
    o_img = _make_distinct_img(seed=888, h=300, w=400)
    cv2.imwrite(str(obb_ds / "train" / "images" / "obb1.jpg"), o_img)
    (obb_ds / "train" / "labels" / "obb1.txt").write_text(
        "2 0.2 0.2 0.8 0.2 0.8 0.8 0.2 0.8\n", encoding="utf-8"
    )

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    counts1 = prepare_dataset(src_root=src, out_root=out1, seed=42, max_side=224, min_px=64)
    counts2 = prepare_dataset(src_root=src, out_root=out2, seed=42, max_side=224, min_px=64)

    # Deterministic splits
    assert counts1 == counts2
    files1 = sorted(str(p.relative_to(out1)) for p in out1.rglob("*.jpg"))
    files2 = sorted(str(p.relative_to(out2)) for p in out2.rglob("*.jpg"))
    assert files1 == files2

    # 20 unique from cls_ds + 1 enclosing-fish YOLO crop + 1 OBB crop = 22 total
    assert len(files1) == 22

    # Every saved image has long side == 224
    sample_saved = cv2.imread(str(out1 / files1[0]))
    assert max(sample_saved.shape[:2]) == 224

