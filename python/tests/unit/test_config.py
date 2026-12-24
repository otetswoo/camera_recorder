from __future__ import annotations

import json

from camera_recorder.config import Config, SCHEMA_VERSION, StoredFocus, StoredProfile


def test_defaults():
    config = Config()
    assert config.schema_version == SCHEMA_VERSION == 2
    assert config.theme == "auto"
    assert config.profile == "standard"
    assert config.width == 1280 and config.height == 720
    assert config.video_codec == "auto" and config.container == "mp4"
    assert config.blur_enabled is False


def test_roundtrip_and_per_camera(tmp_path):
    config = Config(camera="usb-test:0000-fixture", profile="high", audio_enabled=True,
                    theme="dark",
                    video_codec="hevc", container="mkv", audio_codec="opus", audio_bitrate_kbps=96)
    config.camera_profiles["cam"] = StoredProfile(
        "standard", 640, 480, 25, False, 800, "YUYV", True
    )
    config.focus["cam"] = StoredFocus(auto=False, absolute=300)
    path = tmp_path / "config.json"
    config.save(path)

    loaded, warning = Config.load(path)
    assert warning is None
    assert loaded.camera == config.camera
    assert loaded.profile == "high"
    assert loaded.audio_enabled is True
    assert loaded.video_codec == "hevc" and loaded.container == "mkv"
    assert loaded.audio_codec == "opus" and loaded.audio_bitrate_kbps == 96
    assert loaded.theme == "dark"
    stored = loaded.camera_profiles["cam"]
    assert (stored.width, stored.height, stored.format, stored.manual) == (640, 480, "YUYV", True)
    assert stored.bitrate_kbps == 800
    assert loaded.focus["cam"].absolute == 300
    assert not list(tmp_path.glob("*.tmp"))


def test_corrupt_file_falls_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ broken", encoding="utf-8")
    config, warning = Config.load(path)
    assert warning is not None
    assert config.profile == "standard"
    assert config.width == 1280


def test_unknown_fields_survive(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"schema-version": 2, "profile": "minimal", "future-field": {"x": 1}}),
        encoding="utf-8",
    )
    config, warning = Config.load(path)
    assert warning is None
    assert config.extra["future-field"] == {"x": 1}
    config.save(path)
    assert json.loads(path.read_text(encoding="utf-8"))["future-field"] == {"x": 1}


def test_theme_is_normalized():
    assert Config(theme="light").normalize() is None
    config = Config(theme="light")
    config.normalize()
    assert config.theme == "light"
    config.theme = "unknown"
    config.normalize()
    assert config.theme == "auto"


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
    assert config.window_width >= 200


def test_window_size_and_stream_info_survive_without_application_id(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema-version": 2,
                "show-stream-info": True,
                "window-width": 420,
                "window-height": 236,
                "blur-enabled": True,
                "blur-strength": 70,
                "camera-profiles": {
                    "cam": {
                        "kind": "standard",
                        "width": 1280,
                        "height": 720,
                        "fps": 30,
                        "format": "MJPG",
                        "mjpeg": True,
                        "bitrate-kbps": 1800,
                        "manual": True,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    config, warning = Config.load(path)
    assert warning is None
    assert (config.window_width, config.window_height) == (420, 236)
    assert config.show_stream_info is True
    assert config.blur_enabled is True and config.blur_strength == 70
    assert config.camera_profiles["cam"].format == "MJPG"
    config.save(path)
    loaded, warning = Config.load(path)
    assert warning is None
    assert (loaded.window_width, loaded.window_height) == (420, 236)
    assert loaded.show_stream_info is True


def test_legacy_v1_migration(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "schema-version": 1,
                "profile": "small",
                "width": 640,
                "height": 480,
                "fps": 15,
                "mjpeg": False,
                "camera-profiles": {
                    "cam-legacy": {
                        "kind": "economy",
                        "width": 320,
                        "height": 240,
                        "fps": 15,
                        "mjpeg": True,
                        "bitrate-kbps": 250,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    config, warning = Config.load(path)
    assert warning is None
    assert config.schema_version == 2
    assert config.profile == "minimal"
    stored = config.camera_profiles["cam-legacy"]
    assert stored.kind == "minimal"
    assert stored.format == "MJPG" and stored.mjpeg is True
    assert stored.manual is True
    assert stored.bitrate_kbps == 250


def test_reset_creates_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"profile": "high"}', encoding="utf-8")
    config = Config.reset(path)
    loaded, warning = Config.load(path)
    assert warning is None
    assert loaded.profile == config.profile == "standard"


def test_stream_info_setting_roundtrip_and_legacy_default(tmp_path):
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"schema-version": 2, "profile": "standard"}), encoding="utf-8")
    config, warning = Config.load(legacy)
    assert warning is None
    assert config.show_stream_info is False
    config.show_stream_info = True
    config.stream_info_width = 420
    config.stream_info_height = 300
    config.save(legacy)
    loaded, warning = Config.load(legacy)
    assert warning is None
    assert loaded.show_stream_info is True
    assert (loaded.stream_info_width, loaded.stream_info_height) == (420, 300)
    loaded.stream_info_width = 10
    loaded.stream_info_height = 5000
    loaded.normalize()
    assert loaded.stream_info_width == 240
    assert loaded.stream_info_height == 900
