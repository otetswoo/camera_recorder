from __future__ import annotations

import json

from camera_recorder.config import Config, StoredFocus, StoredProfile


def test_defaults():
    config = Config()
    assert config.schema_version == 1
    assert config.profile == "balanced"
    assert config.width == 1280 and config.height == 720
    assert config.blur_enabled is False


def test_roundtrip_and_per_camera(tmp_path):
    config = Config(camera="usb-test:0000-fixture", profile="high", audio_enabled=True)
    config.camera_profiles["cam"] = StoredProfile("balanced", 640, 480, 25, True, 800)
    config.focus["cam"] = StoredFocus(auto=False, absolute=300)
    path = tmp_path / "config.json"
    config.save(path)

    loaded, warning = Config.load(path)
    assert warning is None
    assert loaded.camera == config.camera
    assert loaded.audio_enabled is True
    assert loaded.camera_profiles["cam"].mjpeg is True
    assert loaded.focus["cam"].absolute == 300


def test_corrupt_file_falls_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ broken", encoding="utf-8")
    config, warning = Config.load(path)
    assert warning is not None
    assert config.profile == "balanced"
    assert config.width == 1280


def test_unknown_fields_survive(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"schema-version": 1, "profile": "economy", "future-field": {"x": 1}}),
        encoding="utf-8",
    )
    config, warning = Config.load(path)
    assert warning is None
    assert config.extra["future-field"] == {"x": 1}
    config.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["future-field"] == {"x": 1}


def test_values_are_normalized(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"mic-gain": 500, "blur-strength": 300, "fps": 0, "window-width": 10}),
        encoding="utf-8",
    )
    config, _ = Config.load(path)
    assert config.mic_gain == 200
    assert config.blur_strength == 100
    assert config.fps == 1
    assert config.window_width >= 640
