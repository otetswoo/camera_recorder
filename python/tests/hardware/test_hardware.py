from __future__ import annotations

import os
from pathlib import Path

import pytest

from camera_recorder.audio.discovery import discover_audio
from camera_recorder.camera import v4l2
from camera_recorder.camera.discovery import discover_cameras


pytestmark = [
    pytest.mark.hardware,
    pytest.mark.skipif(os.environ.get("CAMERA_RECORDER_HW") != "1", reason="нужен CAMERA_RECORDER_HW=1"),
]


def test_cameras_are_discovered_from_v4l2():
    cameras = discover_cameras()
    assert cameras, "камеры не найдены"
    for camera in cameras:
        assert camera.id, "у камеры отсутствует устойчивый идентификатор"
        assert camera.path.startswith("/dev/video"), "неожиданный путь устройства"
        assert Path(camera.path).exists(), "устройство камеры недоступно"
        assert camera.modes, "у камеры не найдено поддерживаемых режимов"
        mode = camera.modes[0]
        assert mode.width > 0 and mode.height > 0 and mode.fps > 0


def test_focus_controls_are_reported_consistently():
    cameras = discover_cameras()
    assert cameras, "камеры не найдены"
    for camera in cameras:
        capabilities = v4l2.focus_capabilities(camera.path)
        if not capabilities.supported:
            continue
        assert capabilities.auto is not None or capabilities.absolute is not None
        if capabilities.absolute is not None:
            control = capabilities.absolute
            assert control.minimum <= control.value <= control.maximum
            assert control.step > 0


def test_audio_sources_are_discovered():
    devices = discover_audio(discover_cameras())
    assert devices, "аудиоисточники не найдены"
    for device in devices:
        assert device.id
        assert device.label
