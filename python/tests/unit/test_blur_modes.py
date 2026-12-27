from __future__ import annotations

import time

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from camera_recorder.effects import background_blur
from camera_recorder.effects.background_blur import (
    BlurProcessor,
    BlurSettings,
    blur_frame,
    soften_mask,
)


def _synthetic_mask() -> np.ndarray:
    mask = np.zeros((256, 256), dtype=np.float32)
    cv2.ellipse(mask, (128, 128), (55, 80), 0, 0, 360, 1.0, -1)
    return cv2.GaussianBlur(mask, (0, 0), 2.0)


def _synthetic_frame() -> np.ndarray:
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, size=(360, 640, 3), dtype=np.uint8)
    return frame


class FakePersonSegmenter:
    def __init__(self, masks=None, path=None, threads=2) -> None:
        self.calls = 0
        self.backend = "fake"
        self._masks = list(masks) if masks is not None else [_synthetic_mask()]

    def segment(self, frame):
        index = min(self.calls, len(self._masks) - 1)
        self.calls += 1
        return np.asarray(self._masks[index], dtype=np.float32).copy()


def _install_fake(monkeypatch, masks=None):
    created: list[FakePersonSegmenter] = []

    def factory(path=None, threads=2):
        fake = FakePersonSegmenter(masks=masks, path=path, threads=threads)
        created.append(fake)
        return fake

    monkeypatch.setattr(background_blur, "PersonSegmenter", factory)
    return created


def test_quality_profiles_are_distinct_and_ordered():
    high = BlurSettings(quality="high")
    balanced = BlurSettings(quality="balanced")
    performance = BlurSettings(quality="performance")

    assert high.input_size == balanced.input_size == performance.input_size == 256
    assert high.reuse < balanced.reuse < performance.reuse
    assert high.mask_scale > balanced.mask_scale > performance.mask_scale
    assert high.blur_scale > balanced.blur_scale > performance.blur_scale
    assert high.ema_alpha > balanced.ema_alpha > performance.ema_alpha
    assert performance.mask_erode <= balanced.mask_erode
    assert performance.feather_scale > balanced.feather_scale >= high.feather_scale
    assert len({(s.reuse, s.mask_scale, s.blur_scale, s.ema_alpha) for s in (high, balanced, performance)}) == 3


def test_unknown_quality_falls_back_to_balanced():
    unknown = BlurSettings(quality="unknown")
    balanced = BlurSettings(quality="balanced")
    assert unknown.reuse == balanced.reuse
    assert unknown.mask_scale == balanced.mask_scale
    assert unknown.blur_scale == balanced.blur_scale
    assert unknown.ema_alpha == balanced.ema_alpha


def test_soften_mask_quality_changes_boundary_resolution():
    mask = _synthetic_mask()
    high = soften_mask(
        mask,
        640,
        360,
        50,
        scale=BlurSettings(quality="high").mask_scale,
        erode=BlurSettings(quality="high").mask_erode,
        feather=BlurSettings(quality="high").feather_scale,
    )
    balanced = soften_mask(
        mask,
        640,
        360,
        50,
        scale=BlurSettings(quality="balanced").mask_scale,
        erode=BlurSettings(quality="balanced").mask_erode,
        feather=BlurSettings(quality="balanced").feather_scale,
    )
    performance = soften_mask(
        mask,
        640,
        360,
        50,
        scale=BlurSettings(quality="performance").mask_scale,
        erode=BlurSettings(quality="performance").mask_erode,
        feather=BlurSettings(quality="performance").feather_scale,
    )
    assert high.shape == balanced.shape == performance.shape == (360, 640)
    assert high.dtype == balanced.dtype == performance.dtype == np.float32

    def transition_pixels(result: np.ndarray) -> int:
        return int(((result > 0.05) & (result < 0.95)).sum())

    assert transition_pixels(high) < transition_pixels(performance)
    assert float(np.abs(high - performance).max()) > 0.02
    assert float(np.abs(high - balanced).max()) > 0.005


def test_blur_frame_scale_changes_result_and_is_cheaper():
    frame = _synthetic_frame()
    full = blur_frame(frame, 11.5, 1.0)
    reduced = blur_frame(frame, 11.5, 0.25)
    assert full.shape == reduced.shape == frame.shape
    assert full.dtype == reduced.dtype == np.uint8
    difference = np.abs(full.astype(np.int16) - reduced.astype(np.int16))
    assert float(difference.mean()) > 0.1
    assert int(difference.max()) >= 2

    def best_ms(func, attempts=12) -> float:
        values = []
        for _ in range(attempts):
            started = time.perf_counter()
            func()
            values.append((time.perf_counter() - started) * 1000.0)
        return min(values)

    full_ms = best_ms(lambda: blur_frame(frame, 11.5, 1.0))
    reduced_ms = best_ms(lambda: blur_frame(frame, 11.5, 0.25))
    assert reduced_ms < full_ms * 0.5


def test_processor_inference_rate_follows_quality(monkeypatch):
    frame = _synthetic_frame()
    expected_calls = {"high": 5, "balanced": 3, "performance": 2}
    for quality, calls_expected in expected_calls.items():
        created = _install_fake(monkeypatch)
        processor = BlurProcessor(BlurSettings(quality=quality))
        for _ in range(5):
            processor.process(frame)
        assert created[0].calls == calls_expected, quality


def test_processor_ema_weight_follows_quality(monkeypatch):
    frame = _synthetic_frame()
    zeros = np.zeros((256, 256), dtype=np.float32)
    ones = np.full((256, 256), 1.0, dtype=np.float32)
    frames_needed = {"high": 2, "balanced": 2, "performance": 4}
    for quality, frames in frames_needed.items():
        created = _install_fake(monkeypatch, masks=[zeros, ones])
        settings = BlurSettings(quality=quality)
        processor = BlurProcessor(settings)
        for _ in range(frames):
            processor.process(frame)
        assert created[0].calls == 2, quality
        assert processor._ema is not None
        assert float(processor._ema.mean()) == pytest.approx(settings.ema_alpha, abs=0.02), quality


def test_processor_output_differs_between_high_and_performance(monkeypatch):
    frame = _synthetic_frame()
    mask = _synthetic_mask()
    _install_fake(monkeypatch, masks=[mask])
    high = BlurProcessor(BlurSettings(quality="high"))
    high_result = high.process(frame)
    _install_fake(monkeypatch, masks=[mask])
    performance = BlurProcessor(BlurSettings(quality="performance"))
    performance_result = performance.process(frame)
    assert high_result.shape == performance_result.shape == frame.shape
    assert high_result.dtype == performance_result.dtype == np.uint8
    assert float(np.abs(high_result.astype(np.int16) - performance_result.astype(np.int16)).mean()) > 0.5
    assert high.last_mask_ms >= 0.0
    assert performance.last_mask_ms >= 0.0


def test_processor_update_settings_applies_quality_immediately(monkeypatch):
    frame = _synthetic_frame()
    mask = _synthetic_mask()
    created = _install_fake(monkeypatch, masks=[mask])
    processor = BlurProcessor(BlurSettings(quality="high"))
    for _ in range(4):
        processor.process(frame)
    assert created[0].calls == 4

    processor.update_settings(BlurSettings(quality="performance"))
    processor.process(frame)
    assert created[0].calls == 5
    processor.process(frame)
    processor.process(frame)
    assert created[0].calls == 5
    processor.process(frame)
    assert created[0].calls == 6

    processor.update_settings(BlurSettings(quality="balanced"))
    processor.process(frame)
    assert created[0].calls == 7
    processor.process(frame)
    assert created[0].calls == 8
    assert processor._mask.shape == (256, 256)
    assert processor._ema.shape == (256, 256)


def test_processor_switching_settings_does_not_accumulate_state(monkeypatch):
    frame = _synthetic_frame()
    created = _install_fake(monkeypatch)
    processor = BlurProcessor(BlurSettings(quality="high"))
    for index in range(30):
        quality = ("high", "balanced", "performance")[index % 3]
        processor.update_settings(BlurSettings(quality=quality))
        result = processor.process(frame)
        assert result.shape == frame.shape
        assert result.dtype == np.uint8
    assert processor._mask.shape == (256, 256)
    assert processor._ema.shape == (256, 256)
    assert created[0].calls >= 30
