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


def auto_control(value: int) -> FocusControl:
    return FocusControl(V4L2_CID_FOCUS_AUTO, "Focus, Automatic Continuous", 2, 0, 1, 1, 1, 0, value)


def manual_control(value: int, minimum: int = 20, maximum: int = 800) -> FocusControl:
    return FocusControl(
        V4L2_CID_FOCUS_ABSOLUTE,
        "Focus, Absolute",
        1,
        minimum,
        maximum,
        1,
        minimum,
        0,
        value,
    )


class StubMain(Gtk.Window):
    def __init__(self, blur=(False, "недоступно в тесте"), auto=1, value=300) -> None:
        super().__init__(title="stub")
        self.config = Config()
        self.camera = CameraDevice(id="cam", name="Test Camera", path="/dev/null")
        self.camera.focus = FocusCapabilities(auto=auto_control(auto), absolute=manual_control(value))
        self.encoders = []
        self.audio_devices = []
        self.calls = []
        self._blur = blur
        self._pending_focus = None

    def blur_status(self, force: bool = False):
        return self._blur

    def set_blur_enabled(self, value):
        self.calls.append(("blur-enabled", value))
        return True

    def set_blur_strength(self, value):
        self.calls.append(("blur", value))

    def set_blur_quality(self, value):
        self.calls.append(("blur-quality", value))

    def set_language_setting(self, value):
        from camera_recorder import i18n

        self.calls.append(("language", value))
        self.config.language = value
        i18n.set_language(value)

    def set_focus_auto(self, value):
        self.calls.append(("auto", value))

    def focus_display_value(self):
        if self._pending_focus is not None:
            return self._pending_focus
        return self.camera.focus.absolute_value

    def set_focus_manual_value(self, value):
        self._pending_focus = None
        self.calls.append(("manual-value", value))
        control = self.camera.focus.absolute
        if control is not None:
            self.camera.focus = FocusCapabilities(
                auto=self.camera.focus.auto,
                absolute=FocusControl(
                    control.id,
                    control.name,
                    control.kind,
                    control.minimum,
                    control.maximum,
                    control.step,
                    control.default_value,
                    control.flags,
                    int(value),
                ),
            )

    def set_focus_manual_percent(self, value):
        self.calls.append(("manual", value))


def _pump(duration: float = 0.3) -> None:
    context = GLib.MainContext.default()
    end = time.monotonic() + duration
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        time.sleep(0.01)


def _make(stub: StubMain):
    try:
        Gtk.init()
    except Exception:
        pass
    stub.present()
    settings = SettingsWindow(stub)
    settings.present()
    _pump(0.25)
    return settings


def test_blur_switch_is_sensitive_when_dependencies_are_available():
    stub = StubMain(blur=(True, "модель mediapipe.onnx, OpenCV DNN 5.1.0"))
    settings = _make(stub)
    try:
        assert settings.blur_enabled.get_sensitive() is True
        assert "Доступно" in settings.blur_status.get_text()
        assert "OpenCV DNN" in settings.blur_status.get_text()
        settings.blur_enabled.set_active(True)
        _pump(0.1)
        assert ("blur-enabled", True) in stub.calls
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_blur_switch_is_insensitive_and_shows_reason_when_unavailable():
    stub = StubMain(blur=(False, "не установлены OpenCV и ONNX Runtime"))
    settings = _make(stub)
    try:
        assert settings.blur_enabled.get_sensitive() is False
        assert "Недоступно" in settings.blur_status.get_text()
        assert "OpenCV" in settings.blur_status.get_text()
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_blur_switch_state_updates_on_refresh():
    stub = StubMain(blur=(False, "модель не найдена"))
    settings = _make(stub)
    try:
        assert settings.blur_enabled.get_sensitive() is False
        stub._blur = (True, "модель mediapipe.onnx, OpenCV DNN")
        settings.refresh()
        _pump(0.1)
        assert settings.blur_enabled.get_sensitive() is True
        assert "Доступно" in settings.blur_status.get_text()
        stub._blur = (False, "модель повреждена")
        settings.refresh()
        _pump(0.1)
        assert settings.blur_enabled.get_sensitive() is False
        assert "повреждена" in settings.blur_status.get_text()
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_manual_focus_is_disabled_while_autofocus_is_on():
    stub = StubMain(auto=1, value=300)
    settings = _make(stub)
    try:
        assert settings.focus_scale.get_sensitive() is False
        assert settings.focus_scale.get_value() == 300
        assert "автофокус включён" in settings.focus_status.get_text()
        stub.camera.focus = FocusCapabilities(
            auto=auto_control(0), absolute=manual_control(300)
        )
        settings.refresh()
        _pump(0.1)
        assert settings.focus_scale.get_sensitive() is True
        settings.focus_scale.set_value(600)
        _pump(0.1)
        assert ("manual-value", 600) in stub.calls
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_manual_focus_slider_range_and_value_follow_camera():
    stub = StubMain(auto=0, value=300)
    settings = _make(stub)
    try:
        adjustment = settings.focus_scale.get_adjustment()
        assert adjustment.get_lower() == 20
        assert adjustment.get_upper() == 800
        assert settings.focus_scale.get_value() == 300
        stub.camera.focus = FocusCapabilities(
            auto=auto_control(0), absolute=manual_control(123, minimum=10, maximum=500)
        )
        settings.refresh()
        _pump(0.1)
        adjustment = settings.focus_scale.get_adjustment()
        assert adjustment.get_lower() == 10
        assert adjustment.get_upper() == 500
        assert settings.focus_scale.get_value() == 123
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_manual_focus_slider_keeps_pending_value_during_request():
    stub = StubMain(auto=0, value=300)
    stub._pending_focus = 650
    settings = _make(stub)
    try:
        assert settings.focus_scale.get_value() == 650
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_manual_focus_slider_shows_value_read_back_after_v4l2():
    stub = StubMain(auto=0, value=300)
    settings = _make(stub)
    try:
        settings.focus_scale.set_value(400)
        _pump(0.1)
        assert ("manual-value", 400) in stub.calls
        assert stub.camera.focus.absolute_value == 400
        stub._pending_focus = None
        settings.refresh()
        _pump(0.1)
        assert settings.focus_scale.get_value() == 400
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_focus_controls_absent_for_camera_without_v4l2_focus():
    stub = StubMain(auto=0, value=300)
    stub.camera.focus = FocusCapabilities()
    settings = _make(stub)
    try:
        assert settings.focus_auto.get_sensitive() is False
        assert settings.focus_scale.get_sensitive() is False
        assert "нет" in settings.focus_status.get_text()
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_settings_has_all_recording_controls_and_about():
    from camera_recorder import APP_ID, PROJECT_URL, __version__

    stub = StubMain()
    settings = _make(stub)
    required = (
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
    )
    for name in required:
        assert hasattr(settings, name), name
    assert settings.about_name_label.get_text() == "Camera Recorder"
    assert __version__ in settings.about_version_label.get_text()
    assert "веб-камер" in settings.about_description_label.get_text().lower()
    if PROJECT_URL:
        assert settings.about_link_button is not None
        assert settings.about_link_button.get_uri() == PROJECT_URL
    else:
        assert settings.about_link_button is None
        assert hasattr(settings, "about_link_label")
    settings.close()
    _pump(0.2)
    assert stub.settings_window is None if hasattr(stub, "settings_window") else True


def test_language_interface_and_english_layout():
    from camera_recorder import i18n

    previous = i18n.current_setting()
    stub = StubMain(blur=(True, "model ok"))
    try:
        i18n.set_language("en")
        settings = _make(stub)
        try:
            assert settings.get_title() == "Settings"
            assert settings.language_hint.get_wrap() is True
            assert settings.language_hint.get_text() == (
                "Language changes apply immediately."
            )
            assert settings.language_effective_label.get_text() == (
                "Effective language: English"
            )
            language_model = settings.language_dropdown.get_model()
            language_labels = [
                language_model.get_string(i)
                for i in range(language_model.get_n_items())
            ]
            assert language_labels == ["Automatic", "Russian", "English"]
            profile_model = settings.profile_dropdown.get_model()
            profile_labels = [
                profile_model.get_string(i)
                for i in range(profile_model.get_n_items())
            ]
            assert profile_labels == ["Minimal", "Standard", "High quality"]
            for text in (
                settings.get_title(),
                *language_labels,
                *profile_labels,
                settings.language_hint.get_text(),
                settings.compat_status.get_text(),
            ):
                assert not any("\u0400" <= char <= "\u04ff" for char in text), text
            assert settings.compat_status.get_wrap() is True
            settings.language_dropdown.set_selected(1)
            _pump(0.1)
            assert ("language", "ru") in stub.calls
            assert stub.config.language == "ru"
        finally:
            settings.destroy()
            _pump(0.1)
    finally:
        stub.destroy()
        _pump(0.1)
        i18n.set_language(previous)


def _all_labels(root):
    labels = []

    def walk(widget):
        if isinstance(widget, Gtk.Label):
            labels.append(widget.get_text())
        child = widget.get_first_child()
        while child is not None:
            walk(child)
            child = child.get_next_sibling()

    walk(root)
    return labels


def test_language_is_first_setting_and_switches_immediately(monkeypatch):
    from camera_recorder import i18n

    previous = i18n.current_setting()
    monkeypatch.setattr(i18n, "_locale_from_system", lambda: ["ru_RU.UTF-8"])
    i18n.set_language("ru")
    stub = StubMain(blur=(True, "model ok"))
    stub.config.camera = "cam-save"
    stub.config.profile = "high"
    stub.config.audio_codec = "opus"
    stub.config.audio_bitrate_kbps = 96
    stub.config.blur_strength = 77
    settings = _make(stub)
    try:
        # В новом интерфейсе настройки разбиты на категории; «Интерфейс»
        # расположен предпоследним, перед «О приложении».
        if hasattr(settings, "_pilot_nav_keys"):
            assert settings._pilot_nav_keys[-2:] == ["Интерфейс", "О приложении"]
            settings._pilot_nav_buttons[settings._pilot_nav_keys.index("Интерфейс")].emit("clicked")
            _pump(0.25)
        labels_order = _all_labels(settings.get_child())
        assert "Язык интерфейса" in labels_order
        assert "Тема оформления" in labels_order
        assert labels_order.index("Язык интерфейса") < labels_order.index("Тема оформления")
        assert settings.language_dropdown.get_selected() == 0
        assert settings.language_effective_label.get_text() == "Фактический язык: Русский"

        # ru -> en без перезапуска и пересоздания окна.
        settings.language_dropdown.set_selected(2)
        _pump(0.15)
        assert settings.get_title() == "Settings"
        assert settings.language_hint.get_text() == "Language changes apply immediately."
        assert settings.language_effective_label.get_text() == "Effective language: English"
        labels = _all_labels(settings)
        assert (
            "Interface language" in labels
            and "Single camera" in labels
            and "Recording and files" in labels
        )
        profile_model = settings.profile_dropdown.get_model()
        assert [
            profile_model.get_string(i) for i in range(profile_model.get_n_items())
        ] == ["Minimal", "Standard", "High quality"]
        model = settings.language_dropdown.get_model()
        assert [model.get_string(i) for i in range(model.get_n_items())] == [
            "Automatic", "Russian", "English"
        ]
        assert stub.config.language == "en"

        # en -> ru без перезапуска.
        settings.language_dropdown.set_selected(1)
        _pump(0.15)
        assert settings.get_title() == "Настройки"
        assert settings.language_effective_label.get_text() == "Фактический язык: Русский"
        labels = _all_labels(settings)
        assert (
            "Язык интерфейса" in labels
            and "Одна камера" in labels
            and "Запись и файлы" in labels
        )
        assert stub.config.language == "ru"

        # Автоматический режим сообщает фактически выбранный язык.
        settings.language_dropdown.set_selected(0)
        _pump(0.15)
        assert stub.config.language == "auto"
        assert settings.language_effective_label.get_text() == "Фактический язык: Русский"

        # Остальные настройки не потеряны.
        assert stub.config.camera == "cam-save"
        assert stub.config.profile == "high"
        assert stub.config.audio_codec == "opus"
        assert stub.config.audio_bitrate_kbps == 96
        assert stub.config.blur_strength == 77
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)
        i18n.set_language(previous)


def _iter_widgets(root):
    yield root
    child = root.get_first_child()
    while child is not None:
        yield from _iter_widgets(child)
        child = child.get_next_sibling()


def test_language_switch_preserves_recording_and_updates_error_message(monkeypatch, tmp_path):
    import camera_recorder.config as config_module
    from camera_recorder import i18n
    from camera_recorder.ui import main_window as main_window_module

    previous = i18n.current_setting()
    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    monkeypatch.setattr(i18n, "_locale_from_system", lambda: ["ru_RU.UTF-8"])
    i18n.set_language("ru")
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest")
    app.register(None)
    config = Config()
    config.language = "ru"
    config.camera = "cam-save"
    config.profile = "high"
    config.audio_codec = "aac"
    config.audio_bitrate_kbps = 96
    config.blur_strength = 77
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.1)
    try:
        window._recording = True

        class FakeRecorder:
            elapsed = 1.0
            part_path = None

        recorder = FakeRecorder()
        window.recorder = recorder
        window.show_message(i18n._("Не удалось получить список камер: {}").format("busy"), error=True)
        window.open_settings()
        _pump(0.1)
        settings = window.settings_window
        assert settings is not None

        window.set_language_setting("en")
        _pump(0.1)
        assert window.recorder is recorder
        assert window._recording is True
        assert window.status_label.get_text() == "Failed to get camera list: busy"
        assert "error" in window.status_label.get_css_classes()
        assert window.record_button.get_tooltip_text() == "Stop recording"
        assert settings.get_title() == "Settings"
        assert settings.language_effective_label.get_text() == "Effective language: English"
        assert window.settings_window is settings
        assert window.config.language == "en"
        assert window.config.camera == "cam-save"
        assert window.config.profile == "high"
        assert window.config.audio_codec == "aac"
        assert window.config.audio_bitrate_kbps == 96
        assert window.config.blur_strength == 77

        window.set_language_setting("ru")
        _pump(0.1)
        assert window.recorder is recorder
        assert window._recording is True
        assert window.status_label.get_text() == "Не удалось получить список камер: busy"
        assert settings.get_title() == "Настройки"
        assert window.config.language == "ru"
        assert window.config.camera == "cam-save"
        assert window.config.profile == "high"
        assert window.config.audio_codec == "aac"
        assert window.config.audio_bitrate_kbps == 96
        assert window.config.blur_strength == 77
    finally:
        settings = getattr(window, "settings_window", None)
        if settings is not None:
            settings.destroy()
        window._shutdown()
        window.destroy()
        _pump(0.1)
        i18n.set_language(previous)


def test_profile_selection_is_deferred_and_rapid_choices_are_coalesced():
    stub = StubMain(blur=(True, "model ok"))
    settings = _make(stub)
    holder = {"settings": settings}
    calls: list[str] = []

    def set_profile(key):
        calls.append(key)
        stub.config.profile = key
        # Имитируем синхронное обновление настроек из main.set_profile:
        # при старом обработчике это ломало GTK внутри notify::selected.
        holder["settings"].refresh()

    stub.set_profile = set_profile
    stub._busy = False
    stub.config.camera = "cam-keep"
    stub.config.audio_device = "mic-keep"
    stub.config.blur_strength = 77
    try:
        started = time.monotonic()
        settings.profile_dropdown.set_selected(0)
        assert time.monotonic() - started < 1.0
        assert calls == []
        _pump(0.1)
        assert calls == ["minimal"]
        assert stub.config.profile == "minimal"
        assert stub.config.camera == "cam-keep"
        assert stub.config.audio_device == "mic-keep"
        assert stub.config.blur_strength == 77

        calls.clear()
        settings.profile_dropdown.set_selected(2)
        settings.profile_dropdown.set_selected(0)
        settings.profile_dropdown.set_selected(1)
        assert calls == []
        _pump(0.1)
        assert calls == ["standard"]
        assert stub.config.profile == "standard"

        calls.clear()
        settings.profile_dropdown.set_selected(1)
        _pump(0.1)
        assert calls == []
        assert stub.config.profile == "standard"
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_main_window_queues_latest_profile_while_preview_is_switching(monkeypatch, tmp_path):
    import types
    import camera_recorder.config as config_module
    from camera_recorder import i18n
    from camera_recorder.camera.v4l2 import VideoMode
    from camera_recorder.ui import main_window as main_window_module

    previous = i18n.current_setting()
    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    created = []

    class FakePreview:
        def __init__(self, camera, plan, blur=None, on_error=None, on_frame=None):
            self.plan = plan
            self.actual_mode = types.SimpleNamespace(
                width=plan.width,
                height=plan.height,
                fps=float(plan.capture_fps),
                format=plan.format,
            )
            self.stopped = False
            created.append(self)

        def start(self):
            pass

        def paintable(self):
            return None

        def stop(self):
            self.stopped = True

    monkeypatch.setattr(main_window_module, "PreviewPipeline", FakePreview)
    i18n.set_language("ru")
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.profiles")
    app.register(None)
    config = Config()
    config.camera = "cam"
    config.profile = "standard"
    config.audio_device = "mic-keep"
    config.audio_enabled = True
    config.blur_strength = 77
    window = main_window_module.MainWindow(app, config)
    window.present()
    window.camera = CameraDevice(
        id="cam",
        name="Test Camera",
        path="/dev/null",
        modes=(
            VideoMode(640, 360, 15),
            VideoMode(640, 360, 30),
            VideoMode(1280, 720, 30),
            VideoMode(1920, 1080, 30),
        ),
    )
    window.open_settings()
    _pump(0.1)
    try:
        window.set_profile("minimal")
        window.set_profile("high")
        window.set_profile("standard")
        assert window._busy is True
        assert window._pending_profile == "standard"
        _pump(1.2)
        assert window._busy is False
        assert window._pending_profile is None
        assert window.config.profile == "standard"
        assert window.plan is not None and window.plan.width == 1280
        assert window.config.camera == "cam"
        assert window.config.audio_device == "mic-keep"
        assert window.config.audio_enabled is True
        assert window.config.blur_strength == 77
        assert window.settings_window is not None
        assert window.settings_window.profile_dropdown.get_selected() == 1
        assert len(created) >= 2
    finally:
        settings = getattr(window, "settings_window", None)
        if settings is not None:
            settings.destroy()
        window._shutdown()
        window.destroy()
        _pump(0.1)
        i18n.set_language(previous)
