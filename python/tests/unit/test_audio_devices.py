from __future__ import annotations

import pytest

from camera_recorder.audio.devices import AudioDevice
from camera_recorder.audio.discovery import (
    _friendly_name,
    _match_camera,
    _property_text,
    probe_audio,
)
from camera_recorder.camera.device import CameraDevice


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


def test_usb_microphone_matches_camera_by_vid_pid_not_video_node():
    camera = CameraDevice(
        id="usb-0bda:132d-200901010001",
        name="Auto Focus Camera",
        path="/dev/video2",
        vendor_id="0bda",
        product_id="132d",
    )
    properties = {
        "alsa.components": "USB0bda:132d",
        "alsa.card_name": "Auto Focus Camera",
        "device.description": "Auto Focus Camera Analog Stereo",
    }
    text = _property_text(properties, "alsa_input.usb-XZDCam", "Auto Focus Camera")
    matched = _match_camera([camera], text)
    assert matched is camera
    name = _friendly_name("alsa_input.usb-XZDCam", "Auto Focus Camera", properties, matched)
    assert "Auto Focus Camera" in name and "Встроенный микрофон" in name


def test_usb_microphone_matches_camera_by_model_name_when_components_absent():
    camera = CameraDevice(
        id="usb-1234:5678-serial",
        name="USB Camera Pro",
        path="/dev/video4",
    )
    matched = _match_camera(
        [camera], "USB Camera Pro — Analog Stereo, alsa_input.usb-1234"
    )
    assert matched is camera
    assert _match_camera([camera], "Другой микрофон") is None
