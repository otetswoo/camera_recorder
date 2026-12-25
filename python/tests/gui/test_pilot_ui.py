from __future__ import annotations

import os
import time

import pytest

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from camera_recorder.camera.device import CameraDevice  # noqa: E402
from camera_recorder.camera.v4l2 import FocusCapabilities  # noqa: E402
from camera_recorder.config import Config  # noqa: E402
from camera_recorder.ui import pilot  # noqa: E402
from camera_recorder.ui.settings_window import SettingsWindow  # noqa: E402
from camera_recorder.ui.widgets import CSS, install_css  # noqa: E402

pytestmark = [
    pytest.mark.gui,
    pytest.mark.skipif(
        not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")),
        reason="нужен графический дисплей",
    ),
]


def _pump(duration: float = 0.4) -> None:
    context = GLib.MainContext.default()
    end = time.monotonic() + duration
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        time.sleep(0.01)


def _icon_names(widget) -> list[str]:
    names = []
    if isinstance(widget, Gtk.Image):
        names.append(widget.get_icon_name())
    child = widget.get_first_child()
    while child is not None:
        names.extend(_icon_names(child))
        child = child.get_next_sibling()
    return names


GLib = __import__("gi.repository.GLib", fromlist=["GLib"])


def test_active_variant_is_c_by_default(monkeypatch):
    monkeypatch.delenv(pilot.ENV_VAR, raising=False)
    assert pilot.active_variant() == "C"
    monkeypatch.setenv(pilot.ENV_VAR, " c ")
    assert pilot.active_variant() == "C"
    for value in ("A", "B", "D", ""):
        monkeypatch.setenv(pilot.ENV_VAR, value)
        assert pilot.active_variant() == "C"
    for value in ("off", "0", "none", "base"):
        monkeypatch.setenv(pilot.ENV_VAR, value)
        assert pilot.active_variant() is None


def test_pilot_css_parses_for_c_only():
    try:
        Gtk.init()
    except Exception:
        pass
    for variant in ("A", "B"):
        assert pilot.pilot_css(variant) == ""
    provider = Gtk.CssProvider()
    errors = []
    provider.connect(
        "parsing-error",
        lambda _provider, _section, error, bucket=errors: bucket.append(str(error)),
    )
    css = pilot.pilot_css("C")
    provider.load_from_data((CSS + "\n" + css).encode("utf-8"))
    assert errors == [], errors
    assert ".pilot-c.camera-window" in css
    assert ".record-button.recording" in css
    assert ".save-toast" in css
    assert ":disabled" in css


class _MainStub(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="stub")
        self.header = Gtk.HeaderBar()
        self.bottom_bar = Gtk.Box()
        self.info_panel = Gtk.Box()
        self.status_label = Gtk.Label(label="")
        self.record_button = Gtk.Button(label="●")
        self.camera_dropdown = Gtk.DropDown.new_from_strings(["Camera"])
        self.settings_button = Gtk.Button()
        self.minimal_button = Gtk.Button()
        self.picture = Gtk.Picture()
        self.overlay = Gtk.Overlay()
        self.minimal_panel = Gtk.Box()


def test_setup_main_window_applies_variant_and_adaptive_geometry(monkeypatch):
    for variant in ("C",):
        monkeypatch.setenv(pilot.ENV_VAR, variant)
        stub = _MainStub()
        assert pilot.setup_main_window(stub) == variant
        assert stub.has_css_class(f"pilot-{variant.lower()}")
        assert stub.bottom_bar.has_css_class("pilot-dock")
        assert stub.record_button.has_css_class("pilot-record")
        assert stub.header.has_css_class("pilot-header")
        pilot.apply_adaptive_state(stub, "compact")
        assert stub.bottom_bar.get_halign() == Gtk.Align.CENTER
        assert stub.bottom_bar.get_margin_bottom() == 14
        stub.destroy()


class _SettingsMain(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="stub")
        self.config = Config()
        self.camera = CameraDevice(id="cam", name="Camera", path="/dev/null")
        self.camera.focus = FocusCapabilities(auto=None, absolute=None)
        self.encoders = []
        self.audio_devices = []
        self.calls = []

    def blur_status(self, *args):
        return False, "недоступно в тесте"

    def set_theme_setting(self, value):
        self.calls.append(("theme", value))
        self.config.theme = value


@pytest.mark.parametrize("variant", ["C"])
def test_settings_groups_navigation_and_controls(monkeypatch, variant):
    try:
        Gtk.init()
    except Exception:
        pass
    monkeypatch.setenv(pilot.ENV_VAR, variant)
    install_css()
    main = _SettingsMain()
    main.present()
    settings = SettingsWindow(main)
    settings.present()
    _pump(0.7)
    try:
        assert settings.get_css_classes().count(f"pilot-{variant.lower()}") == 1
        assert len(settings._pilot_groups) == 8
        keys = [key for key, _group in settings._pilot_groups]
        assert keys == [
            "Камера",
            "Запись",
            "Звук",
            "Эффекты изображения",
            "Файлы",
            "Диагностика",
            "Интерфейс",
            "О приложении",
        ]
        for name in (
            "profile_dropdown",
            "resolution_dropdown",
            "fps_dropdown",
            "format_dropdown",
            "codec_dropdown",
            "bitrate_spin",
            "container_dropdown",
            "audio_enabled",
            "audio_dropdown",
            "audio_codec_dropdown",
            "audio_bitrate_spin",
            "folder_label",
            "about_name_label",
            "about_version_label",
            "about_description_label",
            "show_stream_info",
            "focus_scale",
            "gain_scale",
            "blur_scale",
        ):
            assert hasattr(settings, name), name
        assert settings.focus_auto.get_valign() == Gtk.Align.CENTER
        assert settings.focus_auto.get_height() <= 34
        if variant == "A":
            assert settings._pilot_nav_buttons == []
            assert isinstance(settings.get_titlebar(), Gtk.HeaderBar)
            assert settings.theme_dropdown.get_model().get_n_items() == 3
            assert all(group.get_visible() for _key, group in settings._pilot_groups)
            for scale in (settings.focus_scale, settings.gain_scale, settings.blur_scale):
                assert scale.get_width() >= 240, scale.get_width()
        else:
            assert len(settings._pilot_nav_buttons) == 8
            assert settings._pilot_nav_keys[-2:] == ["Интерфейс", "О приложении"]
            for button in settings._pilot_nav_buttons:
                assert _icon_names(button), "у пункта навигации нет иконки"
            for _key, group in settings._pilot_groups:
                assert _icon_names(group), "у заголовка раздела нет иконки"
            assert isinstance(settings.get_titlebar(), Gtk.HeaderBar)
            assert settings.theme_dropdown.get_model().get_n_items() == 3
            # Открыта только одна категория, а не длинный список.
            visible = [key for key, group in settings._pilot_groups if group.get_visible()]
            assert visible == ["Камера"]
            # Переход по категориям: показывается только выбранная страница.
            settings._pilot_nav_buttons[2].emit("clicked")  # Звук
            _pump(0.3)
            visible = [key for key, group in settings._pilot_groups if group.get_visible()]
            assert visible == ["Звук"]
            assert settings.gain_scale.get_width() >= 240
            assert settings.scroller.get_vadjustment().get_value() == 0
            settings._pilot_nav_buttons[6].emit("clicked")  # Интерфейс
            _pump(0.3)
            visible = [key for key, group in settings._pilot_groups if group.get_visible()]
            assert visible == ["Интерфейс"]
            assert settings.theme_dropdown.get_sensitive() is True
            assert settings._pilot_nav_buttons[6].has_css_class("active")
            settings._pilot_nav_buttons[3].emit("clicked")  # Эффекты изображения
            _pump(0.3)
            assert settings.blur_scale.get_width() >= 240
            assert settings.blur_enabled.get_height() <= 34
            settings.theme_dropdown.set_selected(2)  # Тёмная
            _pump(0.3)
            assert ("theme", "dark") in main.calls
            assert main.config.theme == "dark"
            settings.theme_dropdown.set_selected(1)  # Светлая
            _pump(0.3)
            assert ("theme", "light") in main.calls
            assert main.config.theme == "light"
            pilot.apply_theme(settings, "dark")
            assert settings.has_css_class("theme-dark")
        dialog = Gtk.Window(title="dialog")
        assert pilot.setup_dialog(dialog) == variant
        assert dialog.has_css_class("pilot-dialog")
        dialog.destroy()
    finally:
        settings.destroy()
        main.destroy()
        _pump(0.1)


def test_theme_cycle_removes_previous_theme_classes(monkeypatch):
    try:
        Gtk.init()
    except Exception:
        pass
    monkeypatch.setenv(pilot.ENV_VAR, "C")
    install_css()
    win = Gtk.Window(title="theme-cycle")
    win.present()
    _pump(0.2)
    try:
        pilot.apply_theme(win, "light", variant="C")
        _pump(0.25)
        assert win.has_css_class("theme-light") and not win.has_css_class("theme-dark")
        pilot.apply_theme(win, "dark", variant="C")
        _pump(0.25)
        assert win.has_css_class("theme-dark") and not win.has_css_class("theme-light")
        pilot.apply_theme(win, "light", variant="C")
        _pump(0.25)
        assert win.has_css_class("theme-light") and not win.has_css_class("theme-dark")
        pilot.apply_theme(win, "dark", variant="C")
        _pump(0.25)
        assert win.has_css_class("theme-dark") and not win.has_css_class("theme-light")
    finally:
        win.destroy()
        _pump(0.1)


def test_closing_settings_restores_space_toggle(monkeypatch, tmp_path):
    import camera_recorder.config as config_module
    from camera_recorder.ui import main_window as main_window_module

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.spacefocus")
    app.register(None)
    config = Config()
    config.language = "ru"
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.2)
    try:
        window.settings_button.grab_focus()
        _pump(0.1)
        window.open_settings()
        _pump(0.2)
        settings = window.settings_window
        assert settings is not None
        settings.close()
        _pump(0.3)
        assert window.settings_window is None
        assert window.get_focus() is None
        calls = []
        monkeypatch.setattr(window, "toggle_recording", lambda: calls.append("toggle"))
        assert window._on_key(None, Gdk.KEY_space, 0, 0) is True
        assert calls == ["toggle"]
    finally:
        if window.settings_window is not None:
            window.settings_window.destroy()
        window._shutdown()
        window.destroy()
        _pump(0.1)


def test_recording_timer_and_save_notification(monkeypatch):
    from camera_recorder.i18n import set_language
    from camera_recorder.ui.main_window import MainWindow
    from camera_recorder.ui.minimal_mode import MinimalPanel

    try:
        Gtk.init()
    except Exception:
        pass
    previous = set_language("ru")
    try:
        panel = MinimalPanel(lambda: None, lambda: None)
        panel.set_recording(True, 65)
        assert panel.indicator.get_label() == "● 01:05"
        panel.set_recording(False)
        assert panel.indicator.get_label() == "●"

        fake = MainWindow.__new__(MainWindow)
        fake._closing = False
        fake._save_toast_token = 0
        fake._save_toast_timeout_id = 0
        fake._save_toast_message = None
        fake.save_notification = Gtk.Label()
        fake.show_save_notification("/tmp/video.mp4")
        assert fake.save_notification.get_text() == "Файл сохранен /tmp/video.mp4"
        assert fake.save_notification.get_visible() is True
        assert fake._save_toast_timeout_id != 0
        GLib.source_remove(fake._save_toast_timeout_id)

        fake.recorder = object()
        fake.indicator = Gtk.Label(label="●")
        fake._update_info_label = lambda elapsed=None: None
        fake._update_recording_info(75)
        assert fake.indicator.get_label() == "● 01:15"
        fake.recorder = None
        fake.indicator = Gtk.Label(label="● 01:15")
        fake._update_recording_info(0)
        assert fake.indicator.get_label() == "●"
    finally:
        set_language(previous)
