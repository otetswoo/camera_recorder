from __future__ import annotations

from camera_recorder.ui.mic_state import (
    MIC_ACTIVE,
    MIC_ERROR,
    MIC_IDLE,
    MIC_OFF,
    mic_state,
)


def test_mic_off_state():
    state, text = mic_state(audio_enabled=False, recording=False)
    assert state == MIC_OFF
    assert "отключ" in text.lower()


def test_mic_enabled_idle_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=False,
        audio_discovered=True,
        audio_devices=["mic"],
    )
    assert state == MIC_IDLE
    assert "включ" in text.lower()


def test_mic_activity_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=True,
        recording_audio=True,
        audio_discovered=True,
        audio_devices=["mic"],
        activity=True,
    )
    assert state == MIC_ACTIVE
    assert "сигнал" in text.lower()


def test_mic_device_error_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=True,
        recording_audio=False,
        recording_error="Device busy",
        audio_discovered=True,
        audio_devices=[],
    )
    assert state == MIC_ERROR
    assert "Device busy" in text


def test_mic_not_found_error_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=False,
        audio_discovered=True,
        audio_devices=[],
    )
    assert state == MIC_ERROR
    assert "не найден" in text.lower()


def test_mic_activity_without_recording():
    state, text = mic_state(
        audio_enabled=True,
        recording=False,
        audio_discovered=True,
        audio_devices=["mic"],
        activity=True,
    )
    assert state == MIC_ACTIVE
    assert "сигнал" in text.lower()


def test_mic_monitor_error_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=False,
        audio_discovered=True,
        audio_devices=["mic"],
        monitor_error="Device is busy",
    )
    assert state == MIC_ERROR
    assert "Device is busy" in text
