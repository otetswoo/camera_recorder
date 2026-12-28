from __future__ import annotations

import os
import threading
import time
import types

import pytest

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from camera_recorder.camera.device import CameraDevice  # noqa: E402
from camera_recorder.camera.v4l2 import VideoMode  # noqa: E402
from camera_recorder.config import Config  # noqa: E402
from camera_recorder.ui import main_window as main_window_module  # noqa: E402
from camera_recorder.ui.geometry import minimal_window_size  # noqa: E402
from camera_recorder.ui.settings_window import SettingsWindow  # noqa: E402
from camera_recorder.ui.widgets import ui_scale  # noqa: E402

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


def _modes() -> tuple[VideoMode, ...]:
    return (VideoMode(640, 480, 25, False, "YUYV"),)


def _camera(camera_id: str, name: str, path: str) -> CameraDevice:
    return CameraDevice(id=camera_id, name=name, path=path, modes=_modes())


class _SettingsMain(Gtk.Window):
    def __init__(self, cameras=()) -> None:
        super().__init__(title="stub")
        self.config = Config()
        self.camera = None
        self.cameras = list(cameras)
        self.encoders = []
        self.audio_devices = []
        self.calls = []
        self._effects_target = None

    def blur_status(self, *args):
        return False, "недоступно в тесте"

    def minimal_window_target(self):
        return minimal_window_size(self.config.minimal_window_percent, 1920, 1080)

    def set_minimal(self, enabled):
        self.calls.append(("minimal", bool(enabled)))
        self.config.minimal_mode = bool(enabled)

    def set_minimal_window_percent(self, value):
        self.calls.append(("percent", int(value)))
        self.config.minimal_window_percent = int(value)

    def dual_cameras(self):
        if len(self.cameras) < 2:
            return None
        return self.cameras[0], self.cameras[1]

    def set_dual_camera_enabled(self, enabled):
        self.calls.append(("dual-enabled", bool(enabled)))
        if enabled and len(self.cameras) < 2:
            return False
        self.config.dual_camera_enabled = bool(enabled)
        return True

    def set_dual_primary_camera(self, camera_id):
        self.calls.append(("dual-primary", camera_id))
        self.config.dual_primary_camera = camera_id
        return True

    def set_dual_front_camera(self, camera_id):
        self.calls.append(("dual-front", camera_id))
        self.config.dual_front_camera = camera_id
        return True

    def effects_camera_id(self):
        if self._effects_target:
            return self._effects_target
        return self.cameras[0].id if self.cameras else None

    def effects_snapshot(self, camera_id=None):
        from camera_recorder.config import StoredEffects

        target = camera_id or self.effects_camera_id()
        stored = self.config.camera_effects.get(target)
        if stored is not None:
            return stored
        if target and (not self.cameras or target == self.cameras[0].id):
            return StoredEffects(
                self.config.blur_enabled,
                self.config.blur_strength,
                self.config.blur_quality,
                self.config.blur_softness,
            )
        return StoredEffects()

    def set_effects_camera(self, camera_id):
        self.calls.append(("effects-camera", camera_id))
        self._effects_target = camera_id
        return True

    def set_front_mask(self, mask):
        self.calls.append(("mask", mask))
        self.config.front_mask = mask
        return True

    def set_front_mask_position(self, position):
        self.calls.append(("mask-position", position))
        self.config.front_mask_position = position
        return True


def _open_settings(stub):
    try:
        Gtk.init()
    except Exception:
        pass
    stub.present()
    settings = SettingsWindow(stub)
    settings.present()
    _pump(0.3)
    return settings


def test_minimal_mode_controls_in_settings_reflect_and_update_config():
    stub = _SettingsMain()
    stub.config.minimal_window_percent = 55
    settings = _open_settings(stub)
    try:
        assert settings.minimal_mode.get_sensitive() is True
        assert settings.minimal_percent_scale.get_value() == 55
        adjustment = settings.minimal_percent_scale.get_adjustment()
        assert (adjustment.get_lower(), adjustment.get_upper()) == (5, 100)
        assert "55%" in settings.minimal_hint.get_text()
        # Ползунок и переключатель входят в категорию «Интерфейс».
        assert settings.minimal_percent_scale.get_hexpand() is True
        settings.minimal_percent_scale.set_value(70)
        _pump(0.2)
        assert ("percent", 70) in stub.calls
        assert stub.config.minimal_window_percent == 70
        settings.refresh()
        _pump(0.1)
        assert "70%" in settings.minimal_hint.get_text()
        settings.minimal_mode.set_active(True)
        _pump(0.2)
        assert ("minimal", True) in stub.calls
        assert stub.config.minimal_mode is True
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_dual_camera_controls_are_enabled_only_with_two_cameras():
    one = _SettingsMain([_camera("cam-1", "Main Camera", "/dev/video0")])
    settings = _open_settings(one)
    try:
        assert settings.dual_enabled.get_sensitive() is False
        assert settings.dual_primary_dropdown.get_sensitive() is False
        assert settings.dual_front_dropdown.get_sensitive() is False
        assert settings.dual_mask_dropdown.get_sensitive() is False
        assert settings.dual_position_dropdown.get_sensitive() is False
        assert "вторую камеру" in settings.dual_status.get_text()
    finally:
        settings.destroy()
        one.destroy()
        _pump(0.1)

    cam1 = _camera("cam-1", "Main Camera", "/dev/video0")
    cam2 = _camera("cam-2", "Front Camera", "/dev/video2")
    two = _SettingsMain([cam1, cam2])
    settings = _open_settings(two)
    try:
        assert settings.dual_enabled.get_sensitive() is True
        assert settings.dual_primary_dropdown.get_sensitive() is True
        assert settings.dual_front_dropdown.get_sensitive() is True
        assert settings.dual_mask_dropdown.get_sensitive() is True
        assert settings.dual_position_dropdown.get_sensitive() is True
        assert settings.dual_primary_dropdown.get_model().get_n_items() == 2
        assert settings.dual_front_dropdown.get_model().get_n_items() == 2
        assert settings.dual_mask_dropdown.get_model().get_n_items() == 3
        assert settings.dual_position_dropdown.get_model().get_n_items() == 6
        assert settings.dual_primary_dropdown.get_selected() == 0
        assert settings.dual_front_dropdown.get_selected() == 1
        assert "Доступно две камеры" in settings.dual_status.get_text()

        settings.dual_enabled.set_active(True)
        _pump(0.2)
        assert ("dual-enabled", True) in two.calls
        assert two.config.dual_camera_enabled is True

        settings.dual_primary_dropdown.set_selected(1)
        _pump(0.2)
        assert ("dual-primary", "cam-2") in two.calls
        settings.dual_front_dropdown.set_selected(0)
        _pump(0.2)
        assert ("dual-front", "cam-1") in two.calls
        settings.dual_mask_dropdown.set_selected(2)
        _pump(0.2)
        assert ("mask", "circle") in two.calls
        # Смена рамки и положения не должна блокировать главный цикл GTK.
        settings.dual_mask_dropdown.set_selected(1)
        _pump(0.2)
        assert ("mask", "rounded") in two.calls
        settings.dual_position_dropdown.set_selected(3)
        _pump(0.2)
        assert ("mask-position", "bottom-left") in two.calls
    finally:
        settings.destroy()
        two.destroy()
        _pump(0.1)


def test_main_window_minimal_mode_resizes_and_scales_interface(monkeypatch, tmp_path):
    import camera_recorder.config as config_module

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.minimal")
    app.register(None)
    config = Config()
    config.language = "ru"
    config.window_width = 1100
    config.window_height = 720
    config.minimal_window_percent = 50
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.4)
    try:
        window._screen_size = lambda: (1920, 1080)
        normal_width, normal_height = window.get_width(), window.get_height()
        window.set_minimal(True)
        _pump(0.5)
        assert window._minimal is True
        assert window.config.minimal_mode is True
        assert window.header.get_visible() is False
        assert window.bottom_bar.get_visible() is False
        assert window.minimal_panel.get_visible() is True
        target = window.minimal_window_target()
        assert (target.width, target.height) == (960, 540)
        # Под X11/Xvfb GTK может добавить/учесть рамку CSD, поэтому
        # проверяем фактический размер с небольшим допуском.
        width, height = window.get_width(), window.get_height()
        assert abs(width - target.width) <= 16
        assert abs(height - target.height) <= 16
        scale_50 = ui_scale()
        assert 0.5 <= scale_50 < 1.0

        window.set_minimal_window_percent(30)
        _pump(0.5)
        assert window.config.minimal_window_percent == 30
        target = window.minimal_window_target()
        assert (target.width, target.height) == (576, 324)
        width, height = window.get_width(), window.get_height()
        assert abs(width - target.width) <= 16
        assert abs(height - target.height) <= 16
        scale_30 = ui_scale()
        assert scale_30 <= scale_50
        assert scale_30 == 0.5
        assert window.minimal_panel.get_spacing() <= 6

        window.set_minimal(False)
        _pump(0.5)
        assert window._minimal is False
        assert window.header.get_visible() is True
        restored_width, restored_height = window.get_width(), window.get_height()
        assert abs(restored_width - normal_width) <= 16
        assert abs(restored_height - normal_height) <= 16
    finally:
        window._shutdown()
        window.destroy()
        _pump(0.1)


def test_main_window_dual_camera_settings_require_distinct_cameras(monkeypatch, tmp_path):
    import camera_recorder.config as config_module

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.dual")
    app.register(None)
    config = Config()
    config.language = "ru"
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.3)
    try:
        cam1 = _camera("cam-1", "Main Camera", "/dev/video0")
        cam2 = _camera("cam-2", "Front Camera", "/dev/video2")
        calls = []
        window.cameras = [cam1, cam2]
        window.camera = cam1
        window.config.camera = cam1.id
        window.preview = object()
        window._start_camera = lambda camera: calls.append(("start", camera.id))
        window._restart_preview = lambda: calls.append(("restart",))

        assert window.dual_camera_available is True
        pair = window.dual_cameras()
        assert pair is not None and (pair[0].id, pair[1].id) == ("cam-1", "cam-2")

        assert window.set_dual_camera_enabled(True) is True
        assert window.config.dual_camera_enabled is True
        assert window.config.dual_primary_camera == "cam-1"
        assert window.config.dual_front_camera == "cam-2"
        assert calls
        calls.clear()

        # Одна и та же камера не может быть основной и фронтальной.
        assert window.set_dual_front_camera("cam-1") is False
        assert window.config.dual_front_camera == "cam-2"
        assert window.set_dual_primary_camera("cam-2") is True
        assert window.config.dual_primary_camera == "cam-2"
        assert window.config.dual_front_camera == "cam-1"
        calls.clear()

        assert window.set_front_mask("rectangle") is True
        assert window.config.front_mask == "rectangle"
        # Старое значение «oval» нормализуется в круглую рамку.
        assert window.set_front_mask("oval") is True
        assert window.config.front_mask == "circle"
        assert window.set_front_mask_position("bottom-left") is True
        assert window.config.front_mask_position == "bottom-left"
        assert ("restart",) in calls
        calls.clear()

        assert window.set_dual_camera_enabled(False) is True
        assert window.config.dual_camera_enabled is False
        assert calls
    finally:
        window._shutdown()
        window.destroy()
        _pump(0.1)


def test_effects_camera_selector_switches_per_camera_settings():
    from camera_recorder.config import StoredEffects

    cam1 = _camera("cam-1", "Main Camera", "/dev/video0")
    cam2 = _camera("cam-2", "Front Camera", "/dev/video2")
    stub = _SettingsMain([cam1, cam2])
    stub.config.camera_effects["cam-1"] = StoredEffects(True, 60, "high", 30)
    stub.config.camera_effects["cam-2"] = StoredEffects(False, 20, "performance", 10)
    settings = _open_settings(stub)
    try:
        assert settings.effects_camera_dropdown.get_model().get_n_items() == 2
        assert settings.effects_camera_dropdown.get_selected() == 0
        assert settings.blur_enabled.get_active() is True
        assert settings.blur_scale.get_value() == 60
        assert settings.blur_softness.get_value() == 30

        settings.effects_camera_dropdown.set_selected(1)
        _pump(0.2)
        assert ("effects-camera", "cam-2") in stub.calls
        assert settings.blur_enabled.get_active() is False
        assert settings.blur_scale.get_value() == 20
        assert settings.blur_softness.get_value() == 10

        keys = [key for key, _group in settings._pilot_groups]
        assert "Диагностика" not in keys
        interface_group = next(
            group for key, group in settings._pilot_groups if key == "Интерфейс"
        )
        parent = settings.show_stream_info.get_parent()
        inside = False
        while parent is not None:
            if parent is interface_group:
                inside = True
                break
            parent = parent.get_parent()
        assert inside is True
    finally:
        settings.destroy()
        stub.destroy()
        _pump(0.1)


def test_main_window_effects_are_independent_for_each_camera(monkeypatch, tmp_path):
    import camera_recorder.config as config_module
    from camera_recorder.config import StoredEffects

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    monkeypatch.setattr(main_window_module, "blur_available", lambda: (True, "тест"))
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.effects")
    app.register(None)
    config = Config()
    config.language = "ru"
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.3)
    try:
        cam1 = _camera("cam-1", "Main Camera", "/dev/video0")
        cam2 = _camera("cam-2", "Front Camera", "/dev/video2")
        window.cameras = [cam1, cam2]
        window.camera = cam1
        window.config.camera = cam1.id
        window.preview = None
        restarts = []
        window._restart_preview = lambda: restarts.append("restart")
        window._start_camera = lambda camera: restarts.append(("start", camera.id))

        assert window.set_effects_camera("cam-2") is True
        assert window.set_blur_enabled(True) is True
        front = window.effects_snapshot("cam-2")
        main = window.effects_snapshot("cam-1")
        assert front.blur_enabled is True
        assert main.blur_enabled is False

        window.set_blur_strength(75)
        assert window.effects_snapshot("cam-2").blur_strength == 75
        assert window.effects_snapshot("cam-1").blur_strength == 50

        assert window.set_effects_camera("cam-1") is True
        assert window.set_blur_enabled(True) is True
        assert window.effects_snapshot("cam-1").blur_enabled is True
        assert window.effects_snapshot("cam-2").blur_enabled is True
        assert window.set_blur_enabled(False) is True
        assert window.effects_snapshot("cam-1").blur_enabled is False
        assert window.effects_snapshot("cam-2").blur_enabled is True
        # Камера без собственной записи эффектов не наследует чужие настройки.
        cam3 = _camera("cam-3", "Other Camera", "/dev/video4")
        window.cameras.append(cam3)
        window.camera = cam3
        assert window.effects_snapshot("cam-3").blur_enabled is False
    finally:
        window._shutdown()
        window.destroy()
        _pump(0.1)


def test_preview_restart_stops_old_pipeline_off_ui_thread(monkeypatch, tmp_path):
    import camera_recorder.config as config_module

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    stop_info = {}
    main_thread = threading.get_ident()

    class OldPreview:
        worker = None
        front_worker = None

        def stop(self):
            stop_info["thread"] = threading.get_ident()
            stop_info["stopped"] = True

    class FakePreview:
        def __init__(self, camera, plan, **kwargs):
            self.plan = plan
            self.actual_mode = types.SimpleNamespace(
                width=plan.width,
                height=plan.height,
                fps=float(plan.target_fps),
                format=plan.format,
            )
            self.worker = None
            self.front_worker = None
            self.front_camera = kwargs.get("front_camera")

        def start(self):
            pass

        def paintable(self):
            return None

        def stop(self):
            pass

    monkeypatch.setattr(main_window_module, "PreviewPipeline", FakePreview)
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.asyncstop")
    app.register(None)
    config = Config()
    config.language = "ru"
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.3)
    try:
        cam = _camera("cam-1", "Main Camera", "/dev/video0")
        window.cameras = [cam]
        window.camera = cam
        window.config.camera = cam.id
        window.preview = OldPreview()
        window._start_focus = lambda camera: None
        window._refresh_audio_monitor = lambda: None
        window._start_camera(cam)
        deadline = time.monotonic() + 4.0
        while window._busy and time.monotonic() < deadline:
            _pump(0.05)
        assert stop_info.get("stopped") is True
        assert stop_info.get("thread") != main_thread
        assert isinstance(window.preview, FakePreview)
        assert window._busy is False
    finally:
        window._shutdown()
        window.destroy()
        _pump(0.1)


def test_main_window_recovers_from_cancelled_screen_capture(monkeypatch, tmp_path):
    import camera_recorder.config as config_module

    monkeypatch.setattr(config_module, "config_path", lambda: tmp_path / "config.json")
    monkeypatch.setattr(main_window_module.MainWindow, "_setup_monitor", lambda self: None)
    monkeypatch.setattr(
        main_window_module.MainWindow, "_start_initial_tasks", lambda self, *args: False
    )
    try:
        Gtk.init()
    except Exception:
        pass
    app = Gtk.Application(application_id="io.github.otetswoo.camerarecorder.pytest.screenfallback")
    app.register(None)
    config = Config()
    config.language = "ru"
    window = main_window_module.MainWindow(app, config)
    window.present()
    _pump(0.3)
    try:
        screen_cam = CameraDevice(
            id="screen", name="Трансляция экрана", path="", kind="screen", modes=_modes()
        )
        real = _camera("real-1", "Real Camera", "/dev/video0")
        other = _camera("real-2", "Second Camera", "/dev/video2")
        window.cameras = [screen_cam, real, other]
        window.camera = screen_cam
        window._last_non_screen_camera = real
        window.config.camera = "screen"
        window.config.dual_camera_enabled = True
        window.config.dual_primary_camera = "screen"
        window.config.dual_front_camera = "real-1"
        started = []
        window._start_camera = lambda camera: started.append(camera.id)
        assert window._recover_from_screen_error(screen_cam, real, window._camera_generation) is False
        assert started == ["real-1"]
        assert window.config.camera == "real-1"
        assert window.config.dual_primary_camera == "real-1"
        assert window.config.dual_front_camera == "real-2"
    finally:
        window._shutdown()
        window.destroy()
        _pump(0.1)
