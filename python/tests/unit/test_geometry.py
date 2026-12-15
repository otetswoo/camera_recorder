from __future__ import annotations

from camera_recorder.ui.geometry import (
    adaptive_state,
    aspect_ratio,
    fit_window_size,
    is_edge_position,
)


def test_aspect_ratio_known_formats():
    assert abs(aspect_ratio(640, 480) - 4 / 3) < 1e-6
    assert abs(aspect_ratio(1280, 720) - 16 / 9) < 1e-6
    assert abs(aspect_ratio(1920, 1080) - 16 / 9) < 1e-6


def test_fit_window_size_preserves_16_9():
    size = fit_window_size(1280, 720, 1920, 1080, preferred_width=1000)
    assert size.width == 1000
    assert abs(size.width / size.height - 16 / 9) < 0.01
    assert size.state == "large"


def test_fit_window_size_preserves_4_3():
    size = fit_window_size(640, 480, 1920, 1080, preferred_width=1200)
    assert abs(size.width / size.height - 4 / 3) < 0.01
    assert size.width == 1200


def test_fit_window_size_limits_by_height():
    size = fit_window_size(1920, 1080, 1920, 600, preferred_width=1800)
    assert size.height <= 600
    assert abs(size.width / size.height - 16 / 9) < 0.02


def test_fit_window_size_limits_by_width():
    size = fit_window_size(1280, 720, 500, 1080, preferred_width=1000)
    assert size.width <= 500
    assert abs(size.width / size.height - 16 / 9) < 0.03


def test_fit_window_size_portrait():
    size = fit_window_size(720, 1280, 1200, 900, preferred_width=800)
    assert size.height <= 900
    assert abs(size.width / size.height - 720 / 1280) < 0.02


def test_adaptive_states_thresholds():
    assert adaptive_state(1200) == "large"
    assert adaptive_state(960) == "large"
    assert adaptive_state(959) == "medium"
    assert adaptive_state(700) == "medium"
    assert adaptive_state(699) == "compact"
    assert adaptive_state(480) == "compact"
    assert adaptive_state(479) == "tiny"


def test_edge_positions_excluded():
    assert is_edge_position(2, 50, 800, 600)
    assert is_edge_position(400, 2, 800, 600)
    assert is_edge_position(798, 300, 800, 600)
    assert is_edge_position(400, 599, 800, 600)
    assert not is_edge_position(400, 300, 800, 600)
