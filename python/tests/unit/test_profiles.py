from __future__ import annotations

import pytest

from camera_recorder.camera.v4l2 import VideoMode
from camera_recorder.video.profiles import (
    PROFILE_ORDER,
    ModeSelectionError,
    available_formats,
    available_fps,
    available_resolutions,
    build_plan,
    normalize_profile,
    plan_mode,
    resolve_manual_mode,
)


def modes() -> list[VideoMode]:
    return [
        VideoMode(640, 480, 30, False, "YUYV"),
        VideoMode(640, 480, 30, True, "MJPG"),
        VideoMode(1280, 720, 5, False, "YUYV"),
        VideoMode(1280, 720, 30, True, "MJPG"),
        VideoMode(1920, 1080, 2, False, "YUYV"),
        VideoMode(1920, 1080, 30, True, "MJPG"),
    ]


def test_exactly_three_profiles():
    assert PROFILE_ORDER == ("minimal", "standard", "high")
    assert normalize_profile("small") == "minimal"
    assert normalize_profile("balanced") == "standard"
    assert normalize_profile("max") == "high"


def test_standard_prefers_mjpeg_when_raw_fps_too_low():
    plan = plan_mode(modes(), 1280, 720, 25)
    assert plan.width == 1280 and plan.height == 720
    assert plan.mjpeg is True and plan.format == "MJPG"
    assert plan.capture_fps == 30 and plan.target_fps == 25


def test_minimal_uses_smallest_supported_resolution():
    plan, bitrate = build_plan("minimal", modes())
    assert (plan.width, plan.height) == (640, 480)
    assert plan.format == "YUYV"
    assert plan.target_fps <= plan.capture_fps and plan.target_fps == 12
    assert 100 <= bitrate <= 450


def test_minimal_follows_camera_capabilities_not_fixed_resolution():
    camera_modes = [VideoMode(320, 180, 30, False, "YUYV"), VideoMode(1280, 720, 30, True, "MJPG")]
    plan, _ = build_plan("minimal", camera_modes)
    assert (plan.width, plan.height) == (320, 180)
    assert plan.format == "YUYV"


def test_standard_and_high():
    standard, standard_bitrate = build_plan("standard", modes())
    high, high_bitrate = build_plan("high", modes())
    assert (standard.width, standard.height) == (1280, 720)
    assert (high.width, high.height) == (1920, 1080)
    assert high_bitrate > standard_bitrate > 0


def test_all_profiles_build():
    for key in PROFILE_ORDER:
        plan, bitrate = build_plan(key, modes())
        assert plan.width > 0 and plan.height > 0
        assert bitrate > 0
        assert plan.format in ("YUYV", "MJPG")


def test_empty_modes_raise():
    with pytest.raises(ValueError):
        build_plan("standard", [])


def test_manual_resolution_fps_format_lists():
    available = modes()
    assert available_resolutions(available) == [(640, 480), (1280, 720), (1920, 1080)]
    assert available_formats(available, 1280, 720) == ["YUYV", "MJPG"]
    assert available_fps(available, 1280, 720, "YUYV") == [5]
    assert available_fps(available, 1280, 720, "MJPG") == [30]


def test_manual_selection_is_exact_and_does_not_substitute():
    plan = resolve_manual_mode(modes(), 1280, 720, 30, "MJPG")
    assert plan.key == (1280, 720, 30, 30, "MJPG")
    with pytest.raises(ModeSelectionError, match="частота 25"):
        resolve_manual_mode(modes(), 1280, 720, 25, "MJPG")
    with pytest.raises(ModeSelectionError, match="разрешение 800×600"):
        resolve_manual_mode(modes(), 800, 600, 30, "YUYV")
    with pytest.raises(ModeSelectionError, match="частота 30"):
        resolve_manual_mode(modes(), 1280, 720, 30, "YUYV")
