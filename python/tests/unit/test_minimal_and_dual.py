from __future__ import annotations

import json

import pytest

from camera_recorder.camera.device import CameraDevice
from camera_recorder.camera.v4l2 import VideoMode
from camera_recorder.config import (
    Config,
    DEFAULT_MINIMAL_WINDOW_PERCENT,
    MAX_MINIMAL_WINDOW_PERCENT,
    MIN_MINIMAL_WINDOW_PERCENT,
)
from camera_recorder.front_mask import (
    DEFAULT_MASK,
    DEFAULT_MASK_POSITION,
    MASK_CIRCLE,
    MASK_ORDER,
    MASK_POSITION_ORDER,
    MASK_RECTANGLE,
    MASK_ROUNDED,
    mask_labels,
    mask_position_labels,
    mask_position_title,
    mask_title,
    normalize_mask,
    normalize_mask_position,
)
from camera_recorder.ui.geometry import (
    minimal_window_size,
    ui_scale_for_window,
)
from camera_recorder.ui.widgets import scaled_css
from camera_recorder.video.dual import (
    attach_dual_compositor,
    pip_geometry,
    secondary_plan,
)
from camera_recorder.video.profiles import ModePlan


def test_new_config_defaults_and_roundtrip(tmp_path):
    config = Config()
    assert config.minimal_window_percent == DEFAULT_MINIMAL_WINDOW_PERCENT == 40
    assert config.dual_camera_enabled is False
    assert config.dual_primary_camera is None
    assert config.dual_front_camera is None
    assert config.front_mask == DEFAULT_MASK == MASK_ROUNDED
    assert config.front_mask_position == DEFAULT_MASK_POSITION == "top-right"

    config.minimal_window_percent = 65
    config.dual_camera_enabled = True
    config.dual_primary_camera = "usb-main"
    config.dual_front_camera = "usb-front"
    config.front_mask = MASK_CIRCLE
    config.front_mask_position = "bottom-left"
    path = tmp_path / "config.json"
    config.save(path)

    loaded, warning = Config.load(path)
    assert warning is None
    assert loaded.minimal_window_percent == 65
    assert loaded.dual_camera_enabled is True
    assert loaded.dual_primary_camera == "usb-main"
    assert loaded.dual_front_camera == "usb-front"
    assert loaded.front_mask == MASK_CIRCLE
    assert loaded.front_mask_position == "bottom-left"


def test_new_config_values_are_normalized():
    config = Config(
        minimal_window_percent=1,
        dual_primary_camera="  ",
        dual_front_camera="usb-front",
        front_mask="unknown-shape",
        front_mask_position="unknown-corner",
    )
    config.normalize()
    assert config.minimal_window_percent == MIN_MINIMAL_WINDOW_PERCENT
    assert config.dual_primary_camera is None
    assert config.dual_front_camera == "usb-front"
    assert config.front_mask == DEFAULT_MASK
    assert config.front_mask_position == DEFAULT_MASK_POSITION

    config.minimal_window_percent = 500
    config.normalize()
    assert config.minimal_window_percent == MAX_MINIMAL_WINDOW_PERCENT

    # Старый файл без новых полей открывается со значениями по умолчанию.
    loaded = Config.from_dict({"schema-version": 2, "profile": "standard"})
    assert loaded.minimal_window_percent == DEFAULT_MINIMAL_WINDOW_PERCENT
    assert loaded.dual_camera_enabled is False
    assert loaded.front_mask == DEFAULT_MASK


def test_minimal_window_size_is_relative_to_screen_and_clamped():
    size = minimal_window_size(50, 1920, 1080)
    assert (size.width, size.height) == (960, 540)
    assert abs(size.width / size.height - 16 / 9) < 0.01

    full = minimal_window_size(100, 1920, 1080)
    assert (full.width, full.height) == (1920, 1080)

    tiny = minimal_window_size(5, 1920, 1080)
    assert (tiny.width, tiny.height) == (96, 54)
    # До 5% окно может быть совсем небольшим, без старого предела 20%.
    small = minimal_window_size(20, 1024, 768)
    assert (small.width, small.height) == (205, 154)
    assert minimal_window_size(0, 1920, 1080).width == 96
    assert minimal_window_size(999, 1920, 1080).width == 1920


def test_ui_scale_is_proportional_with_floor():
    assert ui_scale_for_window(1100, 720) == 1.0
    assert 0.5 < ui_scale_for_window(880, 576) < 1.0
    assert ui_scale_for_window(550, 360) == 0.5
    assert ui_scale_for_window(0, 0) == 1.0
    assert ui_scale_for_window(1920, 1080) == 1.0


def test_scaled_css_shrinks_sizes_and_handles_unit_scale():
    assert scaled_css(1.0) == ""
    css = scaled_css(0.5)
    assert ".camera-window.camera-window .record-button" in css
    assert "min-width: 27.0px" in css
    assert "min-height: 27.0px" in css
    assert "font-size: 11.0px" in css
    # Базовые размеры не должны остаться в масштабированных правилах.
    assert "min-width: 54.0px" not in css


def test_front_masks_are_normalized_and_have_titles():
    assert MASK_ORDER == (MASK_RECTANGLE, MASK_ROUNDED, MASK_CIRCLE)
    for key in MASK_ORDER:
        assert normalize_mask(key) == key
        assert mask_title(key)
    assert normalize_mask("invalid") == MASK_ROUNDED
    # Старые значения рамок из прежних версий поддерживаются.
    assert normalize_mask("none") == MASK_RECTANGLE
    assert normalize_mask("oval") == MASK_CIRCLE
    assert len(mask_labels()) == len(MASK_ORDER) == 3
    for position in MASK_POSITION_ORDER:
        assert normalize_mask_position(position) == position
        assert mask_position_title(position)
    assert normalize_mask_position("bad") == DEFAULT_MASK_POSITION
    assert len(mask_position_labels()) == len(MASK_POSITION_ORDER) == 6


def test_pip_geometry_within_frame_for_all_masks():
    for mask in MASK_ORDER:
        geometry = pip_geometry(1280, 720, mask)
        assert geometry.width > 0 and geometry.height > 0
        assert geometry.xpos >= 0 and geometry.ypos >= 0
        assert geometry.xpos + geometry.width <= 1280
        assert geometry.ypos + geometry.height <= 720
    circle = pip_geometry(1280, 720, MASK_CIRCLE)
    assert circle.width == circle.height
    rectangle = pip_geometry(1280, 720, MASK_RECTANGLE)
    assert rectangle.width > rectangle.height
    rounded = pip_geometry(1280, 720, MASK_ROUNDED)
    assert (rounded.width, rounded.height) == (rectangle.width, rectangle.height)
    # Маленький кадр не должен давать отрицательные координаты.
    small = pip_geometry(160, 120, MASK_CIRCLE)
    assert small.xpos >= 0 and small.ypos >= 0
    assert small.xpos + small.width <= 160 and small.ypos + small.height <= 120
    top_left = pip_geometry(1280, 720, MASK_ROUNDED, "top-left")
    top_right = pip_geometry(1280, 720, MASK_ROUNDED, "top-right")
    bottom_left = pip_geometry(1280, 720, MASK_ROUNDED, "bottom-left")
    bottom_right = pip_geometry(1280, 720, MASK_ROUNDED, "bottom-right")
    top_center = pip_geometry(1280, 720, MASK_ROUNDED, "top-center")
    bottom_center = pip_geometry(1280, 720, MASK_ROUNDED, "bottom-center")
    assert top_left.xpos < top_center.xpos < top_right.xpos
    assert top_left.ypos == top_center.ypos == top_right.ypos
    assert bottom_left.ypos == bottom_center.ypos == bottom_right.ypos > top_left.ypos
    for geometry in (top_left, top_right, bottom_left, bottom_right, top_center, bottom_center):
        assert geometry.xpos >= 0 and geometry.ypos >= 0
        assert geometry.xpos + geometry.width <= 1280
        assert geometry.ypos + geometry.height <= 720


def test_secondary_plan_uses_front_camera_modes_and_primary_fps():
    modes = (
        VideoMode(320, 240, 15, False, "YUYV"),
        VideoMode(640, 480, 30, False, "YUYV"),
        VideoMode(1280, 720, 30, True, "MJPG"),
    )
    front = CameraDevice(id="front", name="Front", path="/dev/video2", modes=modes)
    primary = ModePlan(1280, 720, 30, 25, False, "YUYV")
    plan = secondary_plan(front, primary)
    assert (plan.width, plan.height) == (640, 480)
    assert plan.target_fps == 25
    assert plan.capture_fps == 30


def test_dual_compositor_builds_pipeline_without_cameras():
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    from camera_recorder.video.pipeline import add_all, ensure_gst, make

    ensure_gst()
    modes = (VideoMode(640, 480, 25, False, "YUYV"),)
    front = CameraDevice(id="front", name="Front", path="/dev/video2", modes=modes)
    pipeline = Gst.Pipeline.new("dual-unit-test")
    primary = [
        make("videotestsrc", pattern="smpte", is_live=True),
        make(
            "capsfilter",
            caps=Gst.Caps.from_string("video/x-raw,width=320,height=180,framerate=10/1"),
        ),
        make("videoconvert"),
        make("tee", name="primary-tee"),
    ]
    add_all(pipeline, primary)
    for left, right in zip(primary, primary[1:]):
        assert left.link(right)
    composition = attach_dual_compositor(
        pipeline,
        primary[-1],
        320,
        180,
        10,
        front,
        MASK_ROUNDED,
        test_pattern=True,
    )
    assert composition.output_tee is not None
    assert composition.compositor.get_name() == "dual-compositor"
    assert composition.geometry.width > composition.geometry.height
    assert composition.overlay is not None
    pipeline.set_state(Gst.State.NULL)


def test_config_stores_effects_per_camera(tmp_path):
    from camera_recorder.config import StoredEffects

    config = Config()
    config.camera_effects["cam-main"] = StoredEffects(True, 70, "high", 40)
    config.camera_effects["cam-front"] = StoredEffects(False, 30, "performance", 20)
    path = tmp_path / "config.json"
    config.save(path)
    loaded, warning = Config.load(path)
    assert warning is None
    main = loaded.effects_for("cam-main")
    front = loaded.effects_for("cam-front")
    assert main is not None and main.blur_enabled is True
    assert (main.blur_strength, main.blur_quality, main.blur_softness) == (70, "high", 40)
    assert front is not None and front.blur_enabled is False
    assert loaded.effects_for("cam-other") is None


def test_screen_source_backend_selection(monkeypatch):
    from camera_recorder.camera import screen as screen_module

    monkeypatch.setattr(screen_module, "_is_wayland_session", lambda: True)
    monkeypatch.setattr(screen_module, "_portal_available", lambda: True)
    assert screen_module.screen_capture_backend() == "portal"
    source = screen_module.screen_source()
    assert source is not None
    assert source.id == screen_module.SCREEN_SOURCE_ID
    assert source.kind == "screen" and source.is_screen
    assert source.modes

    monkeypatch.setattr(screen_module, "_is_wayland_session", lambda: False)
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(screen_module, "_has_element", lambda name: name == "ximagesrc")
    assert screen_module.screen_capture_backend() == "x11"

    monkeypatch.setattr(screen_module, "_has_element", lambda name: False)
    assert screen_module.screen_capture_backend() is None
    assert screen_module.screen_source() is None


def test_screen_portal_request_path_and_close():
    from camera_recorder.camera import screen as screen_module

    class FakeConnection:
        def __init__(self):
            self.calls = []

        def get_unique_name(self):
            return ":1.42"

        def call_sync(self, *args):
            self.calls.append(args)
            return None

    connection = FakeConnection()
    path = screen_module._predict_request_path(connection, "token")
    assert path == "/org/freedesktop/portal/desktop/request/1_42/token"
    session = screen_module.ScreenPortalSession(
        connection=connection, handle="/org/freedesktop/portal/desktop/session/1_42/s"
    )
    session.close()
    assert connection.calls and connection.calls[0][3] == "Close"
    assert session.handle is None
    session.close()  # повторное закрытие безопасно


def test_screen_capture_test_source_builds_chain():
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    from camera_recorder.camera import screen as screen_module
    from camera_recorder.video.pipeline import add_all, ensure_gst, link_many, make

    ensure_gst()
    plan = ModePlan(320, 180, 10, 10, False, "YUYV")
    capture = screen_module.create_screen_capture(plan, test_pattern=True)
    assert capture.backend == "test"
    assert len(capture.elements) == 5
    pipeline = Gst.Pipeline.new("screen-chain-test")
    convert = make("videoconvert", name="out-convert")
    sink = make("fakesink", name="out-sink")
    elements = [*capture.elements, convert, sink]
    add_all(pipeline, elements)
    link_many(elements)
    pipeline.set_state(Gst.State.NULL)
    capture.close()


def test_open_pipewire_remote_duplicates_fd(monkeypatch):
    import os

    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import GLib

    from camera_recorder.camera import screen as screen_module

    read_fd, write_fd = os.pipe()
    try:
        class FakeFDList:
            def get(self, index):
                assert index == 0
                return read_fd

        class FakeConnection:
            def call_with_unix_fd_list_sync(self, *args):
                assert args[3] == "OpenPipeWireRemote"
                return GLib.Variant("(h)", (0,)), FakeFDList()

        duplicated = screen_module._open_pipewire_remote(FakeConnection(), "/session")
        try:
            assert duplicated != read_fd
            assert os.fstat(duplicated).st_ino == os.fstat(read_fd).st_ino
        finally:
            os.close(duplicated)
    finally:
        os.close(read_fd)
        os.close(write_fd)


def test_portal_session_close_releases_fd_and_connection():
    import os

    from camera_recorder.camera import screen as screen_module

    read_fd, write_fd = os.pipe()
    try:
        class FakeConnection:
            def __init__(self):
                self.calls = []
                self.closed = False

            def call_sync(self, *args):
                self.calls.append(args)

            def close_sync(self, _cancellable):
                self.closed = True

        connection = FakeConnection()
        session = screen_module.ScreenPortalSession(
            connection=connection,
            handle="/session",
            fd=read_fd,
            restore_token="old",
        )
        session.close()
        assert connection.calls and connection.calls[0][3] == "Close"
        assert connection.closed is True
        assert session.fd is None and session.handle is None
        session.close()
        with pytest.raises(OSError):
            os.fstat(read_fd)
    finally:
        try:
            os.close(write_fd)
        except OSError:
            pass


def test_config_stores_screen_restore_token(tmp_path):
    config = Config()
    config.screen_restore_token = " restored-token "
    path = tmp_path / "config.json"
    config.save(path)
    loaded, warning = Config.load(path)
    assert warning is None
    assert loaded.screen_restore_token == "restored-token"
    config.screen_restore_token = "   "
    config.normalize()
    assert config.screen_restore_token is None
