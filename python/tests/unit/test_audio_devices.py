from __future__ import annotations

import pytest

from camera_recorder.audio.devices import AudioDevice
from camera_recorder.audio.discovery import probe_audio


def test_audio_device_source_factory():
    assert AudioDevice("pulse:id", "mic", "id", api="pulse").source_factory == "pulsesrc"
    assert AudioDevice("pulse:id", "mic", "id", api="pipewire").source_factory == "pulsesrc"
    assert AudioDevice("alsa:hw:2,0", "mic", "plughw:2,0", api="alsa").source_factory == "alsasrc"


def test_audio_device_unknown_api_is_rejected():
    device = AudioDevice("unknown:id", "mic", "id", api="unknown")
    with pytest.raises(ValueError):
        _ = device.source_factory
    ok, message = probe_audio(device)
    assert ok is False
    assert "неподдерживаемый API" in message


def test_audio_device_detail_contains_api():
    device = AudioDevice("alsa:plughw:2,0", "mic", "plughw:2,0", api="alsa")
    assert "alsa" in device.detail
    assert "alsasrc" in device.source_label
