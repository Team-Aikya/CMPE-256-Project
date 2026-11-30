"""Unit tests for P4-04 trained classifier (p4/model.py & p4/train.py) on a tiny synthetic dataset."""
import json

import cv2
import numpy as np
import pytest

from core.labels import VISUAL_LABELS
from p4.model import ModelClassifier
from p4.train import train_and_save


def _synth_crop(cls: str, seed: int) -> np.ndarray:
    rng = np.random.RandomState(seed)
    img = np.zeros((96, 128, 3), dtype=np.uint8)
    # Blue-ish tank background with slight variation
    img[:, :, 0] = rng.randint(120, 170)
    img[:, :, 1] = rng.randint(70, 110)
    img[:, :, 2] = rng.randint(20, 50)
    # Orange fish body ellipse
    cv2.ellipse(img, (64, 48), (38, 20), 0, 0, 360, (10, 140, 240), -1)
    if cls != "fin_damage":
        tail = np.array([[28, 48], [6, 28], [6, 68]])
        cv2.fillPoly(img, [tail], (10, 120, 220))
    if cls == "white_spots":
        for _ in range(18):
            x = int(rng.randint(36, 92))
            y = int(rng.randint(34, 62))
            cv2.circle(img, (x, y), 2, (255, 255, 255), -1)
    elif cls == "fungus_patch":
        cv2.ellipse(img, (58, 48), (16, 11), 0, 0, 360, (230, 230, 230), -1)
    noise = rng.randint(-6, 7, size=img.shape)
    return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def test_model_classifier_lazy_load_and_missing_weights(tmp_path):
    missing = tmp_path / "does_not_exist.joblib"
    # Constructor must NOT raise even when weights are missing
    clf = ModelClassifier(weights_path=missing)
    with pytest.raises(FileNotFoundError):
        clf.ensure_loaded()
    with pytest.raises(FileNotFoundError):
        clf.predict(np.zeros((32, 32, 3), dtype=np.uint8))


def test_train_and_predict_on_tiny_synthetic_dataset(tmp_path):
    data_dir = tmp_path / "data"
    splits = [("train", 12), ("val", 4), ("test", 4)]
    seed = 0
    for sp, n_per_cls in splits:
        for cls in ("healthy", "white_spots", "fin_damage", "fungus_patch"):
            d = data_dir / sp / cls
            d.mkdir(parents=True, exist_ok=True)
            for k in range(n_per_cls):
                seed += 1
                cv2.imwrite(str(d / f"{cls}_{k}.jpg"), _synth_crop(cls, seed))

    weights_path = tmp_path / "weights" / "model.joblib"
    metrics_path = tmp_path / "train_metrics.json"
    metrics = train_and_save(
        data_dir=data_dir,
        weights_out=weights_path,
        metrics_out=metrics_path,
        seed=42,
        fast=True,
    )

    assert weights_path.is_file()
    assert metrics_path.is_file()
    saved_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert "test_macro_f1_visual" in saved_metrics
    assert metrics["test_macro_f1_visual"] >= 0.75

    clf = ModelClassifier(weights_path=weights_path)
    # Edge cases: 1-px and all-black return zeros
    for edge in (np.zeros((1, 1, 3), dtype=np.uint8), np.zeros((32, 32, 3), dtype=np.uint8)):
        out = clf.predict(edge)
        assert set(out.keys()) == set(VISUAL_LABELS)
        assert "healthy" not in out
        assert all(v == 0.0 for v in out.values())

    # Normal prediction produces valid probabilities
    probs = clf.predict(_synth_crop("white_spots", 9999))
    assert set(probs.keys()) == set(VISUAL_LABELS)
    assert all(0.0 <= v <= 1.0 for v in probs.values())
    assert probs["white_spots"] > 0.5

