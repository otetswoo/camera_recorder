"""Автоматическая проверка окна, минималистичного режима и записи."""

from __future__ import annotations
from ..i18n import _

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

from .. import APP_ID, PROJECT_URL, __version__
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
    app = Gtk.Application(application_id=f"{APP_ID}.selftest")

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
            result["checks"]["no_floating_mode_menu"] = not hasattr(window, "mode_bar") and not any(
                hasattr(window, name)
                for name in (
                    "profile_dropdown",
                    "mode_dropdown",
                    "resolution_dropdown",
                    "fps_dropdown",
                    "format_dropdown",
                    "mode_status_label",
                    "timer_label",
                    "mic_label",
                    "level",
                )
            )
            info_text = window.recording_info_label.get_text()
            result["checks"]["info_text"] = info_text
            result["checks"]["info_top_right"] = bool(
                window.info_panel.get_halign() == Gtk.Align.END
                and window.info_panel.get_valign() == Gtk.Align.START
                and window.recording_info_label.get_parent() is window.info_panel
                and window.info_panel.get_parent() is window.overlay
            )
            result["checks"]["info_has_required_fields"] = all(
                token in info_text
                for token in (".mp4", "H.264", "1280×720", _('Звук'), _('Файл'), _('Битрейт'), _('Поток'))
            )
            result["checks"]["info_has_no_profile"] = not any(
                title in info_text for title in (_('Минимальный'), _('Стандарт'), _('Высокое качество'))
            )
            windows_before = len(list(Gtk.Window.get_toplevels()))
            window.set_show_stream_info(True)
            shown = bool(window.info_panel.get_visible())
            window.set_show_stream_info(False)
            hidden = not window.info_panel.get_visible()
            windows_after = len(list(Gtk.Window.get_toplevels()))
            result["checks"]["stream_info_toggle"] = {
                "shown": shown,
                "hidden": hidden,
                "no_new_window": windows_after == windows_before,
                "no_stream_info_window_attr": not hasattr(window, "stream_info_window"),
                "inline": window.info_panel.get_parent() is window.overlay,
                "persisted_false": Config.load()[0].show_stream_info is False,
            }
            window.set_show_stream_info(True)
            children = []
            child = window.bottom_bar.get_first_child()
            while child is not None:
                children.append(child)
                child = child.get_next_sibling()
            result["checks"]["bottom_bar_children"] = len(children)
            result["checks"]["control_block_ok"] = bool(
                len(children) == 3
                and children[0] is window.record_button
                and children[1] is window.indicator
                and children[2] is window.mic_icon
                and not hasattr(window, "level")
            )
            result["checks"]["mic_state_initial"] = [
                c for c in window.mic_icon.get_css_classes() if c.startswith("mic-")
            ]
            if window.preview is None:
                finish(False, _('предпросмотр не запустился'))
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
            width, height = window.get_width(), window.get_height()
            panel = window.minimal_panel.get_allocation()
            move_center = window._can_start_minimal_move(width / 2, height / 2)
            move_edge = window._can_start_minimal_move(2, 2)
            move_panel = window._can_start_minimal_move(
                panel.x + panel.width / 2, panel.y + panel.height / 2
            )
            adaptive = {}
            adaptive_visibility = {}
            for probe in ((1100, 700), (800, 450), (640, 360), (480, 270), (420, 236)):
                key = f"{probe[0]}x{probe[1]}"
                adaptive[key] = window.set_adaptive_state_for_test(*probe)
                adaptive_visibility[key] = {
                    "title": bool(window.header.get_title_widget().get_visible()),
                    "minimal_button": bool(window.minimal_button.get_visible()),
                    "info_visible": bool(window.info_panel.get_visible()),
                }
            window.set_adaptive_state_for_test(width, height)
            size_unchanged = bool(
                window._minimal
                and window.get_width() == width
                and window.get_height() == height
            )
            result["checks"]["minimal"] = {
                "header_visible": window.header.get_visible(),
                "panel_visible": window.minimal_panel.get_visible(),
                "geometry": geometry,
                "panel_inside_window": panel_inside,
                "size_unchanged": size_unchanged,
                "move_center": move_center,
                "move_edge": move_edge,
                "move_panel": move_panel,
                "adaptive": adaptive,
                "adaptive_visibility": adaptive_visibility,
                "rounded_content": window.overlay.has_css_class("content-clip"),
            }
            minimal_ok = bool(
                not window.header.get_visible()
                and window.minimal_panel.get_visible()
                and panel_inside
                and size_unchanged
                and move_center
                and not move_edge
                and not move_panel
                and adaptive == {
                    "1100x700": "large",
                    "800x450": "medium",
                    "640x360": "compact",
                    "480x270": "compact",
                    "420x236": "tiny",
                }
                and adaptive_visibility["1100x700"]["title"]
                and not adaptive_visibility["800x450"]["title"]
                and not adaptive_visibility["420x236"]["minimal_button"]
                and all(item["info_visible"] for item in adaptive_visibility.values())
                and window.overlay.has_css_class("content-clip")
            )
            min_size, natural_size = window.get_preferred_size()
            compact_ok = bool(
                min_size.width <= 430
                and min_size.height < 320
                and window.picture.get_can_shrink()
                and window.picture.get_content_fit() == Gtk.ContentFit.CONTAIN
            )
            result["checks"]["minimal_min_size"] = [min_size.width, min_size.height]
            result["checks"]["minimal_natural_size"] = [natural_size.width, natural_size.height]
            result["checks"]["minimal_can_shrink"] = bool(window.picture.get_can_shrink())
            result["checks"]["minimal_compact_ok"] = compact_ok
            result["checks"]["minimal_ok"] = minimal_ok
            if not minimal_ok or not compact_ok:
                finish(False, _('минималистичный режим, адаптивность или свободное уменьшение работают неверно'))
                return False
            window.toggle_recording()
            wait_deadline = time.monotonic() + 20.0

            def step_wait_recording():
                if window.recording:
                    GLib.timeout_add_seconds(seconds, step_stop)
                    return False
                if time.monotonic() >= wait_deadline:
                    result["checks"]["recording_start_error"] = _('запись не началась за 20 секунд')
                    finish(False, _('запись не началась за 20 секунд'))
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
            recording_text = window.recording_info_label.get_text()
            result["checks"]["recording_info_text"] = recording_text
            result["checks"]["recording_info_updated"] = all(
                token in recording_text
                for token in (_('Поток:'), _('Кодек:'), _('Файл:'), _('Время:'), _('Битрейт:'), _('Звук:'))
            )
            window.set_show_stream_info(False)
            hidden_during_recording = not window.info_panel.get_visible()
            window.set_show_stream_info(True)
            shown_during_recording = bool(window.info_panel.get_visible())
            result["checks"]["recording_stream_info_toggle"] = {
                "hidden": hidden_during_recording,
                "shown": shown_during_recording,
            }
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
                            "stream=codec_name,width,height,r_frame_rate",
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
            probe_text = ""
            if files:
                try:
                    probe_text = probe.stdout.strip()
                except Exception:  # noqa: BLE001
                    probe_text = ""
            result["checks"]["mp4"] = {"valid": valid, "codec": codec, "probe": probe_text}
            window.set_minimal(False)
            window.open_settings()
            settings = window.settings_window
            result["checks"]["settings"] = bool(settings)
            result["checks"]["settings_visible"] = bool(settings and settings.get_visible())
            required_controls = (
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
            )
            missing = [
                name for name in required_controls if settings is None or not hasattr(settings, name)
            ]
            result["checks"]["settings_controls_missing"] = missing
            about_ok = False
            link_ok = None
            if settings is not None:
                version_text = settings.about_version_label.get_text()
                about_ok = (
                    settings.about_name_label.get_text() == "Camera Recorder"
                    and str(__version__) in version_text
                    and _('веб-камер') in settings.about_description_label.get_text().lower()
                )
                if PROJECT_URL:
                    button = getattr(settings, "about_link_button", None)
                    link_ok = bool(button is not None and button.get_uri() == PROJECT_URL)
                else:
                    link_ok = None
            result["checks"]["about_ok"] = about_ok
            result["checks"]["about_link_uri"] = (
                settings.about_link_button.get_uri()
                if settings is not None and getattr(settings, "about_link_button", None) is not None
                else None
            )
            result["checks"]["about_link_ok"] = link_ok
            if settings is not None:
                settings.close()
            GLib.timeout_add(250, step_settings_reopened)
            return False

        def step_settings_reopened():
            closed = window.settings_window is None
            result["checks"]["settings_closed"] = closed
            window.open_settings()
            reopened = bool(window.settings_window and window.settings_window.get_visible())
            result["checks"]["settings_reopened"] = reopened
            if window.settings_window is not None:
                window.settings_window.close()
            finish(
                bool(result["checks"].get("mp4", {}).get("valid", False))
                and result["checks"]["settings"]
                and not result["checks"]["settings_controls_missing"]
                and result["checks"].get("about_ok", False)
                and result["checks"].get("no_floating_mode_menu", False)
                and result["checks"].get("info_top_right", False)
                and result["checks"].get("info_has_required_fields", False)
                and result["checks"].get("info_has_no_profile", False)
                and all(result["checks"].get("stream_info_toggle", {}).values())
                and all(result["checks"].get("recording_stream_info_toggle", {}).values())
                and result["checks"].get("control_block_ok", False)
                and result["checks"].get("minimal_compact_ok", False)
                and result["checks"].get("recording_info_updated", False)
                and closed
                and reopened
                and result["checks"].get("minimal_ok", False)
                and result["checks"].get("window_mapped", False)
                and result["checks"].get("recording_preview", False)
                and (not use_audio or result["checks"].get("audio_active", False)),
                _('проверка завершена'),
            )
            return False

        def finish(ok: bool, message: str) -> None:
            result["ok"] = bool(ok)
            result["message"] = message
            result["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            path = _write_report(result)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            print(_('Отчёт: {}').format(path))
            application.quit()

        GLib.timeout_add_seconds(4, step_preview)

    app.connect("activate", on_activate)
    app.run([])
    return 0 if result.get("ok") else 1
