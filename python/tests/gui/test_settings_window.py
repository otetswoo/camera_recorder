from __future__ import annotations

import os
import time

import pytest

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from camera_recorder.camera.device import CameraDevice  # noqa: E402
from camera_recorder.camera.v4l2 import (  # noqa: E402
    V4L2_CID_FOCUS_ABSOLUTE,
    V4L2_CID_FOCUS_AUTO,
    FocusCapabilities,
    FocusControl,
)
from camera_recorder.config import Config  # noqa: E402
from camera_recorder.ui.settings_window import SettingsWindow  # noqa: E402

pytestmark = [
    pytest.mark.gui,
    pytest.mark.skipif(
        not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")),
        reason="нужен графический дисплей",
    ),
]


class StubMain(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="stub")
        self.config = Config()
        self.camera = CameraDevice(id="cam", name="Test Camera", path="/dev/null")
        self.camera.focus = FocusCapabilities(
            auto=FocusControl(V4L2_CID_FOCUS_AUTO, "Auto", 2, 0, 1, 1, 1, 0, 1),
            absolute=FocusControl(
                V4L2_CID_FOCUS_ABSOLUTE, "Focus", 1, 20, 800, 1, 20, 0, 300
            ),
        )
        self.encoders = []
        self.audio_devices = []
        self.calls = []

    def blur_status(self):
        return False, "недоступно в тесте"

    def set_focus_auto(self, value):
        self.calls.append(("auto", value))

    def set_focus_manual_percent(self, value):
        self.calls.append(("manual", value))

    def set_mic_gain(self, value):
        self.calls.append(("gain", value))

    def set_blur_strength(self, value):
        self.calls.append(("blur", value))


def _pump(duration: float = 0.5) -> None:
    context = GLib.MainContext.default()
    end = time.monotonic() + duration
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        time.sleep(0.01)


def _walk(widget):
    yield widget
    child = widget.get_first_child()
    while child is not None:
        yield from _walk(child)
        child = child.get_next_sibling()


def test_settings_layout_and_controls():
    try:
        Gtk.init()
    except Exception:
        pass
    main = StubMain()
    main.present()
    settings = SettingsWindow(main)
    settings.present()
    _pump(0.6)
    try:
        assert settings.focus_scale.get_width() >= 260
        assert settings.focus_scale.get_hexpand() is True
        for name in ("gain_scale", "blur_scale"):
            assert getattr(settings, name).get_hexpand() is True
        # В новом интерфейсе настройки разбиты на категории: открываем нужные
        # страницы, чтобы проверить ширину ползунков.
        if hasattr(settings, "_pilot_nav_keys"):
            for key, attr in (("Звук", "gain_scale"), ("Эффекты изображения", "blur_scale")):
                if key in settings._pilot_nav_keys:
                    settings._pilot_nav_buttons[settings._pilot_nav_keys.index(key)].emit("clicked")
                    _pump(0.3)
                    assert getattr(settings, attr).get_width() >= 260
        assert isinstance(settings.get_titlebar(), Gtk.HeaderBar)
        close_buttons = [
            widget
            for widget in _walk(settings)
            if isinstance(widget, Gtk.Button)
            and widget.get_icon_name() == "window-close-symbolic"
        ]
        assert close_buttons == [], "собственная кнопка закрытия дублирует системную"
    finally:
        settings.destroy()
        main.destroy()
        _pump(0.1)


def test_switch_and_slider_callbacks_are_delegated_without_v4l2():
    try:
        Gtk.init()
    except Exception:
        pass
    main = StubMain()
    main.present()
    settings = SettingsWindow(main)
    settings.present()
    _pump(0.3)
    try:
        settings.focus_auto.set_active(False)
        settings.gain_scale.set_value(150)
        settings.blur_scale.set_value(70)
        _pump(0.2)
        assert ("auto", False) in main.calls
        assert ("gain", 150) in main.calls
        assert ("blur", 70) in main.calls
    finally:
        settings.destroy()
        main.destroy()
        _pump(0.1)
