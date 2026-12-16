"""Автоматическая проверка окна, минималистичного режима и записи."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst, Gtk  # noqa: E402

from ..compat import display_backend
from ..config import Config
from ..utils.paths import ensure_dir, log_dir
from .main_window import MainWindow


def _write_report(result: dict) -> Path:
    directory = ensure_dir(log_dir())
    path = directory / f"gui-selftest-{time.strftime('%Y-%m-%d_%H-%M-%S')}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def run_gui_selftest(arguments) -> int:
    seconds = max(2, int(getattr(arguments, "seconds", 4)))
    temporary = tempfile.mkdtemp(prefix="camera-recorder-selftest-")
    os.environ["XDG_CONFIG_HOME"] = str(Path(temporary) / "config")
    os.environ["XDG_STATE_HOME"] = str(Path(temporary) / "state")
    output_dir = Path(temporary) / "videos"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not Gst.is_initialized():
        Gst.init(None)
    result: dict = {
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "output_dir": str(output_dir),
        "backend": display_backend(),
        "gtk": f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}",
        "gstreamer": ".".join(str(part) for part in Gst.version()),
        "checks": {},
        "files": [],
    }
    use_audio = bool(getattr(arguments, "with_audio", False))
    app = Gtk.Application(application_id="org.camera_recorder.GuiSelftest")

    def on_activate(application: Gtk.Application) -> None:
        config = Config()
        config.output_dir = str(output_dir)
        config.audio_enabled = use_audio
        config.minimal_mode = False
        window = MainWindow(application, config)
        window.present()
        result["window"] = {"width": window.get_width(), "height": window.get_height()}

        def step_preview():
            result["checks"]["camera"] = window.camera.name if window.camera else None
            result["checks"]["preview"] = type(window.preview).__name__ if window.preview else None
            result["checks"]["window_mapped"] = bool(window.get_mapped())
            result["checks"]["window_realized"] = bool(window.get_realized())
            if window.preview is None:
                finish(False, "предпросмотр не запустился")
                return False
            try:
                window.fullscreen()
            except Exception as error:  # noqa: BLE001
                result["checks"]["fullscreen_error"] = str(error)
            GLib.timeout_add(500, step_fullscreen)
            return False

        def step_fullscreen():
            try:
                result["checks"]["fullscreen"] = bool(window.is_fullscreen())
                window.unfullscreen()
            except Exception as error:  # noqa: BLE001
                result["checks"]["fullscreen_error"] = str(error)
                result["checks"]["fullscreen"] = False
            GLib.timeout_add(400, step_decorated)
            return False

        def step_decorated():
            try:
                window.set_decorated(False)
                result["checks"]["undecorated_call"] = True
                window.set_decorated(True)
                window.minimize()
                result["checks"]["minimize_call"] = True
            except Exception as error:  # noqa: BLE001
                result["checks"]["window_control_error"] = str(error)
            GLib.timeout_add(300, step_restore)
            return False

        def step_restore():
            window.present()
            window.set_minimal(True)
            GLib.timeout_add(500, step_minimal)
            return False

        def step_minimal():
            geometry = window.minimal_panel_geometry()
            panel_inside = (
                geometry[4] >= 0
                and geometry[4] + geometry[5] <= geometry[2]
            )
            plan = window.plan
            aspect_ok = bool(
                plan is not None
                and window.get_height() > 0
                and abs(window.get_width() / window.get_height() - plan.width / plan.height) < 0.05
            )
            width, height = window.get_width(), window.get_height()
            panel = window.minimal_panel.get_allocation()
            move_center = window._can_start_minimal_move(width / 2, height / 2)
            move_edge = window._can_start_minimal_move(2, 2)
            move_panel = window._can_start_minimal_move(
                panel.x + panel.width / 2, panel.y + panel.height / 2
            )
            adaptive = {}
            for probe in (1100, 800, 600, 400):
                adaptive[str(probe)] = window.set_adaptive_state_for_test(probe)
            window.set_adaptive_state_for_test(width)
            result["checks"]["minimal"] = {
                "header_visible": window.header.get_visible(),
                "panel_visible": window.minimal_panel.get_visible(),
                "geometry": geometry,
                "panel_inside_window": panel_inside,
                "aspect_ok": aspect_ok,
                "aspect": round(width / max(1, height), 4),
                "target_aspect": round(plan.width / plan.height, 4) if plan else None,
                "move_center": move_center,
                "move_edge": move_edge,
                "move_panel": move_panel,
                "adaptive": adaptive,
                "rounded_content": window.overlay.has_css_class("content-clip"),
            }
            minimal_ok = bool(
                not window.header.get_visible()
                and window.minimal_panel.get_visible()
                and panel_inside
                and aspect_ok
                and move_center
                and not move_edge
                and not move_panel
                and adaptive == {
                    "1100": "large",
                    "800": "medium",
                    "600": "compact",
                    "400": "tiny",
                }
                and window.overlay.has_css_class("content-clip")
            )
            result["checks"]["minimal_ok"] = minimal_ok
            if not minimal_ok:
                finish(False, "минималистичный режим или адаптивность работают неверно")
                return False
            window.toggle_recording()
            wait_deadline = time.monotonic() + 20.0

            def step_wait_recording():
                if window.recording:
                    GLib.timeout_add_seconds(seconds, step_stop)
                    return False
                if time.monotonic() >= wait_deadline:
                    result["checks"]["recording_start_error"] = "запись не началась за 20 секунд"
                    finish(False, "запись не началась за 20 секунд")
                    return False
                GLib.timeout_add(200, step_wait_recording)
                return False

            GLib.timeout_add(200, step_wait_recording)
            return False

        def step_stop():
            result["checks"]["recording_started"] = window.recording
            result["checks"]["recording_preview"] = bool(
                window.recorder is not None and window.recorder.paintable() is not None
            )
            if window.recorder is not None:
                result["checks"]["audio_active"] = bool(window.recorder.audio_active)
                if window.recorder.audio_error:
                    result["checks"]["audio_error"] = window.recorder.audio_error
                window.toggle_recording()
            GLib.timeout_add_seconds(4, step_finish_recording)
            return False

        def step_finish_recording():
            files = sorted(output_dir.glob("*.mp4"))
            result["files"] = [str(path) for path in files]
            valid = False
            codec = None
            if files:
                try:
                    probe = subprocess.run(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "stream=codec_name",
                            "-of",
                            "default=nw=1",
                            str(files[-1]),
                        ],
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    valid = probe.returncode == 0
                    codec = probe.stdout.strip()
                except (OSError, subprocess.TimeoutExpired):
                    valid = False
            result["checks"]["mp4"] = {"valid": valid, "codec": codec}
            window.set_minimal(False)
            window.open_settings()
            result["checks"]["settings"] = bool(window.settings_window)
            result["checks"]["settings_visible"] = bool(
                window.settings_window and window.settings_window.get_visible()
            )
            finish(
                valid
                and result["checks"]["settings"]
                and result["checks"].get("minimal_ok", False)
                and result["checks"].get("window_mapped", False)
                and result["checks"].get("recording_preview", False)
                and (not use_audio or result["checks"].get("audio_active", False)),
                "проверка завершена",
            )
            return False

        def finish(ok: bool, message: str) -> None:
            result["ok"] = bool(ok)
            result["message"] = message
            result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            path = _write_report(result)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            print(f"Отчёт: {path}")
            application.quit()

        GLib.timeout_add_seconds(4, step_preview)

    app.connect("activate", on_activate)
    app.run([])
    return 0 if result.get("ok") else 1
