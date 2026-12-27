from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")

from camera_recorder.effects.background_blur import blend_with_mask, soften_mask


def test_soften_mask_shape_range_and_center():
    mask = np.zeros((256, 256), dtype=np.float32)
    mask[80:170, 60:200] = 1.0
    result = soften_mask(mask, 640, 360, softness=50)
    assert result.shape == (360, 640)
    assert result.dtype == np.float32
    assert float(result.min()) >= 0.0
    assert float(result.max()) <= 1.0
    assert result[180, 320] > 0.8
    assert result[0, 0] < 0.05


def test_soften_mask_is_soft_at_boundary():
    mask = np.zeros((256, 256), dtype=np.float32)
    mask[:, 64:] = 1.0
    result = soften_mask(mask, 512, 288, softness=80)
    row = result[144]
    boundary = [value for value in row if 0.05 < value < 0.95]
    assert boundary, "граница маски должна содержать промежуточные значения"


def test_blend_uses_mask_and_has_no_overflow():
    frame = np.zeros((4, 4, 3), dtype=np.uint8)
    frame[:, :] = (10, 20, 30)
    blurred = np.zeros((4, 4, 3), dtype=np.uint8)
    blurred[:, :] = (200, 210, 220)
    mask = np.zeros((4, 4), dtype=np.float32)
    mask[0, 0] = 1.0
    result = blend_with_mask(frame, blurred, mask)
    assert result.dtype == np.uint8
    assert result.shape == frame.shape
    assert tuple(result[0, 0]) == (10, 20, 30)
    assert tuple(result[3, 3]) == (200, 210, 220)
    assert result.max() <= 255


def test_blend_saturates_without_wrap():
    frame = np.full((2, 2, 3), 255, dtype=np.uint8)
    blurred = np.full((2, 2, 3), 255, dtype=np.uint8)
    mask = np.ones((2, 2), dtype=np.float32)
    result = blend_with_mask(frame, blurred, mask)
    assert result.min() == 255
    assert result.max() == 255
