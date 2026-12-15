from __future__ import annotations

import pytest

from camera_recorder.camera.v4l2 import VideoMode
from camera_recorder.video.profiles import PROFILE_ORDER, build_plan, plan_mode


def modes() -> list[VideoMode]:
    return [
        VideoMode(640, 480, 30, False),
        VideoMode(640, 480, 30, True),
        VideoMode(1280, 720, 5, False),
        VideoMode(1280, 720, 30, True),
        VideoMode(1920, 1080, 2, False),
        VideoMode(1920, 1080, 30, True),
    ]


def test_balanced_prefers_mjpeg_when_raw_fps_too_low():
    plan = plan_mode(modes(), 1280, 720, 25)
    assert plan.width == 1280 and plan.height == 720
    assert plan.mjpeg is True
    assert plan.capture_fps == 30
    assert plan.target_fps == 25


def test_economy_uses_640x480():
    plan, bitrate = build_plan("economy", modes())
    assert (plan.width, plan.height) == (640, 480)
    assert plan.mjpeg is False
    assert bitrate == 400


def test_minimal_size_prefers_smallest_area_and_10fps():
    plan, bitrate = build_plan("small", modes())
    assert plan.width * plan.height == 640 * 480
    assert plan.capture_fps >= 10
    assert bitrate == 250


def test_max_resolution():
    plan, _ = build_plan("max", modes())
    assert plan.width * plan.height == 1920 * 1080


def test_all_profiles_build():
    for key in PROFILE_ORDER:
        plan, bitrate = build_plan(key, modes())
        assert plan.width > 0 and plan.height > 0
        assert bitrate > 0


def test_empty_modes_raise():
    with pytest.raises(ValueError):
        build_plan("balanced", [])
