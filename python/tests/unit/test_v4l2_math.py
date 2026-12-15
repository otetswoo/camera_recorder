from __future__ import annotations

from camera_recorder.camera.v4l2 import (
    V4L2_CTRL_FLAG_INACTIVE,
    FocusCapabilities,
    FocusControl,
)


def control(minimum=20, maximum=800, step=1, value=20, flags=0):
    return FocusControl(
        id=0x009A090A,
        name="Focus, Absolute",
        kind=1,
        minimum=minimum,
        maximum=maximum,
        step=step,
        default_value=minimum,
        flags=flags,
        value=value,
    )


def test_percent_to_driver_range():
    item = control()
    assert item.value_for_percent(0) == 20
    assert item.value_for_percent(50) == 410
    assert item.value_for_percent(100) == 800


def test_step_is_respected():
    item = control(0, 100, 10, 0)
    assert item.value_for_percent(54) == 50
    assert item.value_for_percent(96) == 100


def test_percent_from_value():
    item = control(20, 800, 1, 410)
    assert abs(item.percent - 50.0) < 0.01


def test_inactive_flag():
    assert control(flags=V4L2_CTRL_FLAG_INACTIVE).inactive is True


def test_missing_controls_are_not_support():
    caps = FocusCapabilities()
    assert caps.supported is False
    caps.auto = FocusControl(0x009A090C, "Auto", 2, 0, 1, 1, 1, 0, 1)
    assert caps.supported is True
    assert caps.auto_enabled is True
