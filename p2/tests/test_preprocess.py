import math

import numpy as np

from core.schemas import Clip
from p2.preprocess import prepare, stride_for


def test_stride_for_common_fps_values():
    assert stride_for(Clip("x", "empty:", fps=5), 5) == 1
    assert stride_for(Clip("x", "empty:", fps=25), 5) == 5
    assert stride_for(Clip("x", "empty:", fps=30), 5) == 6
    assert stride_for(Clip("x", "empty:", fps=60), 5) == 12


def test_stride_for_invalid_values_is_one():
    for fps in (0, -1, float("nan"), float("inf")):
        assert stride_for(Clip("x", "empty:", fps=fps), 5) == 1


def test_prepare_preserves_aspect_ratio_and_caps_long_side():
    frame = np.zeros((100, 200, 3), dtype=np.uint8)
    out = prepare(frame, 50)
    assert out.shape[:2] == (25, 50)

