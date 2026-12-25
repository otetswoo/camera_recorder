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


def test_mic_monitor_error_keeps_enabled_idle_state():
    state, text = mic_state(
        audio_enabled=True,
        recording=False,
        audio_discovered=True,
        audio_devices=["mic"],
        monitor_error="Device is busy",
    )
    assert state == MIC_IDLE
    assert "включ" in text.lower()
    assert "Device is busy" in text


def test_apply_mic_state_uses_distinct_icons_for_idle_and_active():
    from camera_recorder.ui.mic_state import apply_mic_state

    class _Image:
        def __init__(self) -> None:
            self.classes: set[str] = set()
            self.icon_name = None
            self.tooltip = None
            self.visible = False

        def remove_css_class(self, name):
            self.classes.discard(name)

        def add_css_class(self, name):
            self.classes.add(name)

        def set_from_icon_name(self, name):
            self.icon_name = name

        def set_tooltip_text(self, text):
            self.tooltip = text

        def set_visible(self, visible):
            self.visible = visible

    idle = _Image()
    active = _Image()
    off = _Image()
    apply_mic_state(idle, MIC_IDLE, "idle")
    apply_mic_state(active, MIC_ACTIVE, "active")
    apply_mic_state(off, MIC_OFF, "off")
    assert "mic-idle" in idle.classes
    assert "mic-active" in active.classes
    assert "mic-off" in off.classes
    assert idle.icon_name != active.icon_name
    assert idle.icon_name != off.icon_name
