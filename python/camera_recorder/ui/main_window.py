"""Главное окно Camera Recorder."""

from __future__ import annotations
from ..i18n import (
    _,
    normalize_language,
    register_listener,
    render_message,
    set_language,
    unregister_listener,
)

import logging
import shutil
import subprocess
import threading
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gdk, GLib, Gst, Gtk  # noqa: E402

from .. import APP_NAME
from ..audio.discovery import discover_audio, probe_audio
from ..audio.devices import AudioDevice
from ..audio.monitor import AudioLevelMonitor
from ..audio.recording import db_to_amplitude, peaks_to_amplitude
from ..camera.device import CameraDevice
from ..camera.discovery import discover_cameras, signature
from ..camera.focus_worker import FocusWorker
from ..camera.screen import SCREEN_SOURCE_ID, screen_source
from ..camera.v4l2 import FocusCapabilities
from ..config import (
    Config,
    MAX_MINIMAL_WINDOW_PERCENT,
    MIN_MINIMAL_WINDOW_PERCENT,
    StoredEffects,
    StoredFocus,
    StoredProfile,
    normalize_theme,
)
from ..front_mask import (
    MASK_ORDER,
    mask_labels,
    normalize_mask,
    normalize_mask_position,
    normalize_mask_size,
)
from ..effects.background_blur import BlurSettings, blur_available
from ..utils.paths import human_bytes, unique_path
from ..video import compatibility, encoders
from ..video.pipeline import PipelineError
from ..video.preview import PreviewPipeline
from ..video.profiles import (
    PROFILE_ORDER,
    PROFILES,
    profile_title,
    ModePlan,
    ModeSelectionError,
    available_formats,
    available_fps,
    available_resolutions,
    build_plan,
    normalize_profile,
    plan_from_mode,
    resolve_manual_mode,
)
from ..video.session import RecordingPipeline, RecordingPipelineError, SessionOptions
from . import pilot
from .minimal_mode import MinimalPanel
from .geometry import (
    EDGE_DRAG_MARGIN,
    WindowSize,
    adaptive_state,
    is_edge_position,
    minimal_window_size,
    ui_scale_for_window,
)
from .mic_state import apply_mic_state, mic_state
from .settings_window import SettingsWindow
from .tray import SystemTray
from .widgets import (
    format_duration,
    icon_button,
    icon_toggle_button,
    install_css,
    record_button,
    set_ui_scale,
)

log = logging.getLogger(__name__)

_SPACE_MODIFIERS = (
    Gdk.ModifierType.CONTROL_MASK
    | Gdk.ModifierType.ALT_MASK
    | Gdk.ModifierType.SHIFT_MASK
    | Gdk.ModifierType.SUPER_MASK
    | Gdk.ModifierType.META_MASK
)


def _shorten_label(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, application: Gtk.Application, config: Config, warning: str | None = None) -> None:
        super().__init__(application=application, title=APP_NAME)
        set_language(config.language)
        self.config = config
        self.cameras: list[CameraDevice] = []
        self.camera: CameraDevice | None = None
        self.preview: PreviewPipeline | None = None
        self.recorder: RecordingPipeline | None = None
        self.plan: ModePlan | None = None
        self.focus_worker: FocusWorker | None = None
        self.audio_devices: list[AudioDevice] = []
        self.encoders: list[encoders.EncoderInfo] = []
        self.settings_window: SettingsWindow | None = None

        self._busy = False
        self._busy_purpose = ""
        self._preview_cancel: threading.Event | None = None
        self._preview_error: str | None = None
        self._pending_profile: str | None = None
        self._recording = False
        self._closing = False
        self._minimal = False
        self._normal_window_size: tuple[int, int] | None = None
        self._space_pressed = False
        self._updating_camera = False
        self._discovering = False
        self._rescan_id = 0
        self._timer_id = 0
        self._size_id = 0
        self._status_token = 0
        self._status_timeout_id = 0
        self._status_message = None
        self._save_toast_token = 0
        self._save_toast_timeout_id = 0
        self._save_toast_message = None
        self._level_smoothed = 0.0
        self._last_peak_db = -60.0
        self._level_updated_at = 0.0
        self._mic_activity = False
        self._mic_active_until = 0.0
        self._audio_discovered = False
        self._discovering_audio = False
        self._audio_discovery_error: str | None = None
        self._audio_monitor: AudioLevelMonitor | None = None
        self._audio_monitor_generation = 0
        self._audio_monitor_target: tuple[str, int] | None = None
        self._audio_monitor_error: str | None = None
        self._monitor = None
        self._monitor_snapshot = frozenset()
        self._pending_manual_percent: float | None = None
        self._pending_manual_value: int | None = None
        self._manual_timer = 0
        self._focus_pending = False
        self._focus_user_value: int | None = None
        self._blur_cache: tuple[bool, str] | None = None
        self._blur_error_reported = False
        self._effects_camera_id: str | None = None
        self._legacy_effects_migrated = False
        self._last_non_screen_camera: CameraDevice | None = None
        self._adaptive_state = "large"
        self._move_gesture = None
        self._updating_mode = False
        self._camera_generation = 0
        self._last_plan: ModePlan | None = None
        self._last_bitrate = 1200
        self._recording_meta: dict = {}
        self._countdown_remaining = 0
        self._countdown_source_id = 0
        self._tray: SystemTray | None = None

        self.set_default_size(config.window_width, config.window_height)
        self.add_css_class("camera-window")
        install_css()
        self._build_ui()
        pilot.setup_main_window(self, theme=self.config.theme)
        self._language_listener = self._retranslate_ui
        register_listener(self._language_listener)
        self.connect("close-request", self._on_close)
        self._setup_monitor()
        self._setup_tray()

        self.connect("notify::default-width", self._on_window_resized)
        self.connect("notify::default-height", self._on_window_resized)
        self._size_id = GLib.timeout_add(250, self._check_size)
        self._timer_id = GLib.timeout_add(400, self._tick)
        GLib.idle_add(self._start_initial_tasks, warning)

    def _setup_tray(self) -> None:
        try:
            self._tray = SystemTray(
                on_show=self._tray_show,
                on_toggle=self._tray_toggle,
                on_quit=self._tray_quit,
            )
        except Exception as error:  # noqa: BLE001 - трей не должен мешать запуску
            log.debug("трей недоступен: %s", error)
            self._tray = None

    def _tray_show(self) -> None:
        self.present()

    def _tray_toggle(self) -> None:
        self.toggle_recording()

    def _tray_quit(self) -> None:
        self.close()

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        self.header = Gtk.HeaderBar()
        self.set_titlebar(self.header)
        title = Gtk.Label(label=APP_NAME)
        title.add_css_class("title")
        self.header.set_title_widget(title)

        self.camera_dropdown = Gtk.DropDown(model=Gtk.StringList.new([_('Поиск камер…')]))
        self.camera_dropdown.set_tooltip_text(_('Выбор камеры'))
        self.camera_dropdown.connect("notify::selected", self._on_camera_selected)
        self.header.pack_start(self.camera_dropdown)

        self.swap_cameras_button = icon_button(
            "object-flip-horizontal-symbolic",
            _('Сменить камеры'),
        )
        self.swap_cameras_button.set_visible(False)
        self.swap_cameras_button.connect("clicked", lambda _button: self.swap_dual_cameras())
        self.header.pack_start(self.swap_cameras_button)

        self.settings_button = icon_button("emblem-system-symbolic", _('Настройки'))
        self.settings_button.connect("clicked", lambda _button: self.open_settings())

        self.folder_button = icon_button(
            "folder-symbolic",
            _('Открыть папку сохранения видео'),
        )
        self.folder_button.connect("clicked", lambda _button: self.open_output_folder())

        self.mode_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.mode_bar.add_css_class("mode-switch")

        self.single_mode_button = icon_toggle_button(
            "camera-web-symbolic",
            _('Одна камера'),
        )
        self.single_mode_button.connect("toggled", self._on_single_mode_toggled)
        self.mode_bar.append(self.single_mode_button)

        self.dual_mode_button = icon_toggle_button(
            "camera-video-symbolic",
            _('Режим двух камер'),
        )
        self.dual_mode_button.connect("toggled", self._on_dual_mode_toggled)
        self.mode_bar.append(self.dual_mode_button)

        self.screencast_button = icon_toggle_button(
            "video-display-symbolic",
            _('Скринкаст'),
        )
        self.screencast_button.connect("toggled", self._on_screencast_toggled)
        self.mode_bar.append(self.screencast_button)

        self.minimal_button = icon_button(
            "view-fullscreen-symbolic",
            _('Минимальный режим'),
        )
        self.minimal_button.connect("clicked", lambda _button: self.set_minimal(True))
        self.mode_bar.append(self.minimal_button)

        self.header.pack_end(self.settings_button)
        self.header.pack_end(self.folder_button)
        self.header.pack_end(self.mode_bar)

        self.overlay = Gtk.Overlay()
        self.overlay.add_css_class("content-clip")
        self.overlay.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_child(self.overlay)

        self.picture = Gtk.Picture()
        self.picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        # Без этого Gtk.Picture может запрашивать размер, близкий к размеру кадра.
        self.picture.set_can_shrink(True)
        self.picture.set_hexpand(True)
        self.picture.set_vexpand(True)
        self.picture.add_css_class("preview-picture")
        self.picture.add_css_class("rounded-picture")
        self.picture.set_overflow(Gtk.Overflow.HIDDEN)
        self.overlay.set_child(self.picture)

        self.info_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.info_panel.add_css_class("info-panel")
        self.info_panel.set_halign(Gtk.Align.END)
        self.info_panel.set_valign(Gtk.Align.START)
        self.info_panel.set_margin_top(14)
        self.info_panel.set_margin_start(14)
        self.info_panel.set_margin_end(14)
        self.overlay.add_overlay(self.info_panel)

        self.recording_info_label = Gtk.Label(label="", xalign=1)
        self.recording_info_label.add_css_class("recording-info")
        self.recording_info_label.set_wrap(True)
        self.recording_info_label.set_max_width_chars(46)
        self.recording_info_label.set_natural_wrap_mode(Gtk.NaturalWrapMode.WORD)
        self.recording_info_label.set_halign(Gtk.Align.END)
        self.info_panel.append(self.recording_info_label)

        self.status_label = Gtk.Label(label="", xalign=0)
        self.status_label.add_css_class("status-label")
        self.status_label.set_wrap(True)
        self.status_label.set_max_width_chars(40)
        self.status_label.set_natural_wrap_mode(Gtk.NaturalWrapMode.WORD)
        self.status_label.set_halign(Gtk.Align.START)
        self.status_label.set_valign(Gtk.Align.START)
        self.status_label.set_margin_top(14)
        self.status_label.set_margin_start(14)
        self.status_label.set_margin_end(14)
        self.status_label.set_visible(False)
        self.overlay.add_overlay(self.status_label)

        self.save_notification = Gtk.Label(label="", xalign=0.5)
        self.save_notification.add_css_class("save-toast")
        self.save_notification.set_wrap(True)
        self.save_notification.set_max_width_chars(70)
        self.save_notification.set_natural_wrap_mode(Gtk.NaturalWrapMode.WORD)
        self.save_notification.set_halign(Gtk.Align.CENTER)
        self.save_notification.set_valign(Gtk.Align.END)
        self.save_notification.set_margin_bottom(96)
        self.save_notification.set_margin_start(20)
        self.save_notification.set_margin_end(20)
        self.save_notification.set_visible(False)
        self.overlay.add_overlay(self.save_notification)

        self.bottom_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.bottom_bar.add_css_class("bottom-bar")
        self.bottom_bar.set_halign(Gtk.Align.CENTER)
        self.bottom_bar.set_valign(Gtk.Align.END)
        self.bottom_bar.set_margin_bottom(18)
        self.overlay.add_overlay(self.bottom_bar)

        self.record_button = record_button()
        self.record_button.connect("clicked", lambda _button: self.toggle_recording())
        self.bottom_bar.append(self.record_button)

        self.indicator = Gtk.Label(label="●")
        self.indicator.add_css_class("record-indicator")
        self.indicator.set_visible(False)
        self.bottom_bar.append(self.indicator)

        self.mic_icon = Gtk.Image()
        self.mic_icon.set_pixel_size(20)
        apply_mic_state(self.mic_icon, "off", _('Микрофон отключён'))
        self.bottom_bar.append(self.mic_icon)

        self.minimal_panel = MinimalPanel(self.toggle_recording, lambda: self.set_minimal(False))
        self.minimal_panel.set_visible(False)
        self.overlay.add_overlay(self.minimal_panel)

        controller = Gtk.EventControllerKey.new()
        controller.connect("key-pressed", self._on_key)
        controller.connect("key-released", self._on_key_released)
        self.add_controller(controller)
        self.connect("notify::is-active", self._on_active_changed)

        # Перемещение минималистичного окна штатным GDK-механизмом. CAPTURE
        # позволяет увидеть нажатие раньше кнопок, но событие не забирается,
        # если под указателем находится интерактивный элемент.
        gesture = Gtk.GestureClick.new()
        gesture.set_button(1)
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        gesture.connect("pressed", self._on_move_pressed)
        self.add_controller(gesture)
        self._move_gesture = gesture
        self._update_idle_info()
        self._apply_stream_info_visibility()
        self._update_audio_indicator()
        self._update_mode_buttons()
        self.connect("map", self._on_main_mapped)

    # --------------------------------------------------------------- startup
    def _start_initial_tasks(self, warning: str | None):
        if warning:
            self.show_message(warning, error=True)
        self._reconcile_media_selection(notify=True)
        if self.config.minimal_mode:
            self.set_minimal(True)
        self._discover_cameras_async()
        self._verify_encoders_async()
        self._discover_audio_async()
        return False

    def _run_async(self, function, on_done) -> None:
        def worker():
            try:
                result = function()
                error = None
            except Exception as exception:  # noqa: BLE001 - ошибка показывается в UI
                log.exception("фоновая операция завершилась ошибкой")
                result, error = None, exception
            GLib.idle_add(lambda: on_done(result, error))

        threading.Thread(target=worker, daemon=True).start()

    def _discover_cameras_async(self) -> None:
        if self._discovering:
            return
        self._discovering = True

        def work():
            found = list(discover_cameras())
            screen = screen_source()
            if screen is not None and not any(item.id == SCREEN_SOURCE_ID for item in found):
                found.append(screen)
            return found

        self._run_async(work, self._on_cameras)

    def _on_cameras(self, cameras, error) -> None:
        self._discovering = False
        if error is not None:
            self.show_message(_('Не удалось получить список камер: {}').format(error), error=True)
            return
        self._apply_cameras(cameras or [])

    def _apply_cameras(self, cameras: list[CameraDevice]) -> None:
        old_signature = signature(self.cameras)
        old_dual_key = self._dual_preview_key()
        self.cameras = cameras
        self._update_mode_buttons()
        if not cameras:
            self._camera_generation += 1
            self._stop_preview()
            self.camera = None
            self.plan = None
            self._rebuild_camera_dropdown([])
            self._sync_mode_controls(None)
            self.show_message(_('Камеры не найдены. Подключите камеру.'), error=False)
            self.record_button.set_sensitive(False)
            return

        current = None
        if self.config.dual_camera_enabled and len(cameras) >= 2:
            primary_id = self.config.dual_primary_camera
            if primary_id:
                current = next(
                    (item for item in cameras if item.id == primary_id or item.matches(primary_id)),
                    None,
                )
        if current is None and self.camera is not None:
            current = next((item for item in cameras if item.id == self.camera.id), None)
        if current is None and self.config.camera:
            current = next((item for item in cameras if item.matches(self.config.camera)), None)
        if current is None:
            # По умолчанию выбираем обычную камеру, а не трансляцию экрана:
            # иначе после отмены разрешения portal приложение снова запрашивало
            # бы его при каждом запуске.
            non_screen = [item for item in cameras if not getattr(item, "is_screen", False)]
            if non_screen:
                current = non_screen[0]
        if current is None:
            self._rebuild_camera_dropdown(cameras, None)
            self.camera = None
            self.plan = None
            self._sync_mode_controls(None)
            self.record_button.set_sensitive(False)
            self._discover_audio_async()
            return
        self._migrate_legacy_effects(current.id)
        self._rebuild_camera_dropdown(cameras, current)

        new_dual_key = self._dual_preview_key()
        same = (
            self.preview is not None
            and self.camera is not None
            and current.id == self.camera.id
            and current.path == self.camera.path
            and old_dual_key == new_dual_key
        )
        if not same:
            log.info("выбрана камера %s (%s)", current.name, current.path)
            self._start_camera(current)
        elif signature(cameras) != old_signature:
            self.show_message(_('Камера: {}').format(current.name))
        self._discover_audio_async()

    def _dropdown_cameras(self, cameras: list[CameraDevice] | None = None) -> list[CameraDevice]:
        items = list(self.cameras if cameras is None else cameras)
        if self._is_screencast_mode():
            return [
                item
                for item in items
                if not self._is_screen_camera(item) and getattr(item, "modes", ())
            ]
        return items

    def _dropdown_selected_camera(self) -> CameraDevice | None:
        if self._is_screencast_mode():
            pair = self.dual_active_pair()
            if pair is not None:
                return pair[1]
            return self._camera_by_id(self.config.dual_front_camera)
        return self.camera

    def _rebuild_camera_dropdown(self, cameras: list[CameraDevice], current: CameraDevice | None = None) -> None:
        self._updating_camera = True
        items = self._dropdown_cameras(cameras)
        labels = [_shorten_label(item.label, 20) for item in items] or [_('Камеры не найдены')]
        model = Gtk.StringList.new(labels)
        self.camera_dropdown.set_model(model)
        selected = self._dropdown_selected_camera() if self._is_screencast_mode() else current
        if selected is not None and selected not in items:
            selected = current if current in items else None
        if selected is not None:
            self.camera_dropdown.set_tooltip_text(_('Выбор камеры: {}').format(selected.label))
        else:
            self.camera_dropdown.set_tooltip_text(_('Выбор камеры'))
        if selected is not None:
            index = next((i for i, item in enumerate(items) if item.id == selected.id), 0)
            self.camera_dropdown.set_selected(index)
        else:
            self.camera_dropdown.set_selected(0)
        self._updating_camera = False

    def _on_camera_selected(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating_camera:
            return
        index = widget.get_selected()
        items = self._dropdown_cameras()
        if 0 <= index < len(items):
            candidate = items[index]
            if self._is_screencast_mode():
                if self._is_screen_camera(candidate):
                    self._sync_camera_dropdown_selection()
                    return
                self.switch_screencast_camera(candidate)
                return
            if self.camera is None or candidate.id != self.camera.id:
                self.switch_camera(candidate)

    def switch_screencast_camera(self, camera: CameraDevice) -> None:
        if self._is_screen_camera(camera):
            self._sync_camera_dropdown_selection()
            return
        if self._busy and self._busy_purpose != "preview":
            self._sync_camera_dropdown_selection()
            return
        if self.recording or self.recorder is not None:
            self.show_message(
                _('Во время записи камеру сменить нельзя — остановите запись.'), error=True
            )
            self._rebuild_camera_dropdown(self.cameras, self.camera)
            return
        pair = self.dual_active_pair()
        if pair is None or pair[1].id == camera.id:
            self._sync_camera_dropdown_selection()
            return
        if self.set_dual_front_camera(camera.id):
            self._sync_camera_dropdown_selection()
        else:
            self._sync_camera_dropdown_selection()

    def switch_camera(self, camera: CameraDevice) -> None:
        if self._busy and self._busy_purpose != "preview":
            self._sync_camera_dropdown_selection()
            return
        if self.recording or self.recorder is not None:
            self.show_message(
                _('Во время записи камеру сменить нельзя — остановите запись.'), error=True
            )
            self._rebuild_camera_dropdown(self.cameras, self.camera)
            return
        if self._is_screencast_mode():
            self.switch_screencast_camera(camera)
            return
        self._start_camera(camera)

    def _sync_camera_dropdown_selection(self) -> None:
        if not hasattr(self, "camera_dropdown"):
            return
        items = self._dropdown_cameras()
        current = self._dropdown_selected_camera()
        if current is None:
            return
        index = next(
            (i for i, item in enumerate(items) if item.id == current.id),
            None,
        )
        if index is None:
            self._rebuild_camera_dropdown(self.cameras, self.camera)
            return
        self._updating_camera = True
        try:
            self.camera_dropdown.set_selected(index)
            self.camera_dropdown.set_tooltip_text(
                _('Выбор камеры: {}').format(current.label)
            )
        finally:
            self._updating_camera = False

    def _current_mode_key(self) -> str:
        if self._is_screencast_mode():
            return "screencast"
        if self._is_dual_camera_mode():
            return "dual"
        return "single"

    def _screen_quality_bitrate(
        self, camera: CameraDevice, kind: str, plan: ModePlan, bitrate: int
    ) -> int:
        if not self._is_screen_camera(camera):
            return bitrate
        # Старый общий дефолт 1200 Кбит/с (и наследованный им профиль
        # скринкаста) даёт сильные артефакты на 720p и выше при движении.
        # Поднимаем только явно заниженный устаревший битрейт, сохраняя
        # возможность вручную выбрать более высокий/низкий в разумных пределах.
        if int(bitrate) > 1500:
            return bitrate
        pixels = max(1, int(plan.width) * int(plan.height))
        fps = max(1, int(plan.target_fps))
        factor = 0.25 if normalize_profile(kind) == "minimal" else 0.35
        recommended = int(pixels * fps * factor / 1000)
        floor = 1500 if normalize_profile(kind) == "minimal" else 2000
        return max(floor, min(20000, recommended))

    def _saved_plan_for_camera(self, camera: CameraDevice) -> tuple[str, ModePlan, int, bool, str | None]:
        modes = list(camera.modes)
        kind = normalize_profile(self.config.profile)
        mode_stored = self.config.mode_profile_for(self._current_mode_key())
        stored = mode_stored or self.config.profile_for(camera.id)
        warning = None
        if stored is not None:
            kind = normalize_profile(stored.kind)
            if stored.manual:
                try:
                    plan = resolve_manual_mode(
                        modes, stored.width, stored.height, stored.fps, stored.format
                    )
                    return kind, plan, stored.bitrate_kbps, True, None
                except ModeSelectionError as error:
                    plan, bitrate = build_plan(kind, modes)
                    warning = (
                        _('Сохранённый режим камеры недоступен ({}); выбран совместимый {}').format(error, plan.label)
                    )
                    return kind, plan, bitrate, False, warning
            plan, bitrate = build_plan(kind, modes)
            if mode_stored is not None and int(stored.bitrate_kbps or 0) > 0:
                bitrate = int(stored.bitrate_kbps)
            return kind, plan, bitrate, False, None
        plan, bitrate = build_plan(kind, modes)
        return kind, plan, bitrate, False, None

    def _start_camera(self, camera: CameraDevice) -> None:
        if not camera.modes:
            self.show_message(_('Камера {} не сообщила доступные режимы').format(camera.name), error=True)
            self._sync_camera_dropdown_selection()
            return
        if self._recording or (self._busy and self._busy_purpose != "preview"):
            self._sync_camera_dropdown_selection()
            return
        self._camera_generation += 1
        generation = self._camera_generation
        self._pending_profile = None
        self._stop_focus_worker()
        previous_preview = self._detach_preview()
        self.camera = camera
        self.config.camera = camera.id
        self._sync_camera_dropdown_selection()
        if not getattr(camera, "is_screen", False):
            self._last_non_screen_camera = camera
        front_camera = None
        screencast_screen = getattr(camera, "is_screen", False)
        allow_front = not (
            screencast_screen and not bool(self.config.screencast_camera_enabled)
        )
        if self.config.dual_camera_enabled and len(self.cameras) >= 2 and allow_front:
            self.config.dual_primary_camera = camera.id
            front = self._camera_by_id(self.config.dual_front_camera)
            if (
                front is None
                or front.id == camera.id
                or front.path == camera.path
                or self._is_screen_camera(front)
            ):
                front = next(
                    (
                        item
                        for item in self.cameras
                        if item.id != camera.id
                        and item.path != camera.path
                        and not self._is_screen_camera(item)
                    ),
                    None,
                )
                self.config.dual_front_camera = front.id if front is not None else None
            if front is not None:
                front_camera = front
        self._refresh_audio_monitor()
        try:
            kind, plan, bitrate, manual, warning = self._saved_plan_for_camera(camera)
            plan = self._apply_screencast_output_plan(camera, plan)
            bitrate = self._screen_quality_bitrate(camera, kind, plan, bitrate)
        except (ModeSelectionError, ValueError) as error:
            if self._preview_cancel is not None:
                self._preview_cancel.set()
                self._preview_cancel = None
            self._busy = False
            self._busy_purpose = ""
            self._set_busy_ui(False)
            self._stop_preview_async(previous_preview)
            self.show_message(str(error), error=True)
            self.record_button.set_sensitive(False)
            self._sync_mode_controls(None)
            return
        self._start_focus(camera)

        blur = self._blur_for(camera.id, notify=True)
        front_blur = self._blur_for(front_camera.id) if front_camera is not None else None
        screen_source_active = bool(getattr(camera, "is_screen", False)) or (
            front_camera is not None and getattr(front_camera, "is_screen", False)
        )
        self._busy = True
        self._busy_purpose = "preview"
        self._set_busy_ui(
            True,
            _('Ожидание разрешения на трансляцию экрана…')
            if screen_source_active
            else _('Применение режима камеры…'),
        )
        self._launch_preview(
            camera,
            plan,
            bitrate,
            kind,
            manual,
            warning,
            generation,
            blur,
            front_camera=front_camera,
            front_mask=self.config.front_mask if front_camera is not None else "none",
            front_mask_position=(
                self.config.front_mask_position if front_camera is not None else None
            ),
            front_mask_size=(
                self.config.front_mask_size if front_camera is not None else None
            ),
            front_blur=front_blur,
            screen_restore_token=(
                self.config.screen_restore_token if screen_source_active else None
            ),
            previous_preview=previous_preview,
        )

    def _pipeline_screen_restore_token(self, pipeline) -> str | None:
        tokens: list[str] = []
        capture = getattr(pipeline, "screen_capture", None)
        if capture is not None:
            token = getattr(capture, "restore_token", None)
            if token:
                tokens.append(str(token))
        dual = getattr(pipeline, "dual", None)
        if dual is not None:
            capture = getattr(dual, "front_screen_capture", None)
            if capture is not None:
                token = getattr(capture, "restore_token", None)
                if token:
                    tokens.append(str(token))
        return tokens[0] if tokens else None

    def _remember_screen_restore_token(self, pipeline) -> bool:
        token = self._pipeline_screen_restore_token(pipeline)
        if token and token != self.config.screen_restore_token:
            self.config.screen_restore_token = token
            return True
        return False

    def _recover_from_screen_error(self, camera, front_camera, generation: int) -> bool:
        if self._closing or generation != self._camera_generation or self._recording or self._busy:
            return False
        if getattr(camera, "is_screen", False):
            fallback = self._last_non_screen_camera
            if fallback is None or self._camera_by_id(fallback.id) is None:
                fallback = next(
                    (
                        item
                        for item in self.cameras
                        if not getattr(item, "is_screen", False) and item.modes
                    ),
                    None,
                )
            if fallback is not None:
                self.config.camera = fallback.id
                if self.config.dual_camera_enabled and self.config.dual_primary_camera in (
                    None,
                    "",
                    SCREEN_SOURCE_ID,
                ):
                    self.config.dual_primary_camera = fallback.id
                if self.config.dual_front_camera in (None, fallback.id, fallback.path):
                    other = next(
                        (
                            item
                            for item in self.cameras
                            if item.id != fallback.id
                            and item.path != fallback.path
                            and not getattr(item, "is_screen", False)
                            and item.modes
                        ),
                        None,
                    )
                    self.config.dual_front_camera = other.id if other is not None else None
                self._save_config()
                self.show_message(
                    _('Трансляция экрана недоступна; выбрана камера {}').format(fallback.name)
                )
                self._start_camera(fallback)
            else:
                # Не оставляем экран стартовым источником после отмены/ошибки:
                # иначе при следующем запуске снова появится запрос разрешения.
                self.config.camera = None
                self._save_config()
            return False
        if front_camera is not None and getattr(front_camera, "is_screen", False):
            replacement = next(
                (
                    item
                    for item in self.cameras
                    if item.id != camera.id
                    and item.path != camera.path
                    and not getattr(item, "is_screen", False)
                    and item.modes
                ),
                None,
            )
            if replacement is not None:
                self.config.dual_front_camera = replacement.id
                self._save_config()
                self.show_message(
                    _('Трансляция экрана недоступна; фронтальная камера: {}').format(
                        replacement.name
                    )
                )
                self._start_camera(camera)
            else:
                self.config.dual_camera_enabled = False
                self.config.dual_front_camera = None
                self._save_config()
                self.show_message(
                    _('Трансляция экрана недоступна; двухкамерный режим выключен.')
                )
                self._start_camera(camera)
            return False
        return False

    def _current_front_camera(self):
        if not self.config.dual_camera_enabled or self.camera is None:
            return None
        pair = self.dual_active_pair()
        if pair is None:
            return None
        primary, front = pair
        if primary.id == self.camera.id or primary.path == self.camera.path:
            return front
        return None

    def _current_blur(self):
        return self._blur_for(self.camera.id, notify=True) if self.camera is not None else None

    def _effects_camera(self) -> CameraDevice | None:
        target = self._camera_by_id(self._effects_camera_id)
        if target is not None:
            return target
        if self.camera is not None:
            return self.camera
        return self.cameras[0] if self.cameras else None

    def effects_camera_id(self) -> str | None:
        camera = self._effects_camera()
        return camera.id if camera is not None else None

    def set_effects_camera(self, camera_id: str) -> bool:
        camera = self._camera_by_id(camera_id)
        if camera is None:
            self._refresh_settings()
            return False
        self._effects_camera_id = camera.id
        self._refresh_settings()
        return True

    def _migrate_legacy_effects(self, camera_id: str | None) -> None:
        """Один раз переносит старые глобальные настройки размытия на одну камеру."""
        if self._legacy_effects_migrated or not camera_id:
            return
        self._legacy_effects_migrated = True
        if self.config.camera_effects:
            return
        legacy = StoredEffects(
            blur_enabled=bool(self.config.blur_enabled),
            blur_strength=int(self.config.blur_strength),
            blur_quality=str(self.config.blur_quality),
            blur_softness=int(self.config.blur_softness),
        )
        if (
            legacy.blur_enabled
            or legacy.blur_strength != 50
            or legacy.blur_quality != "balanced"
            or legacy.blur_softness != 50
        ):
            self.config.camera_effects[camera_id] = legacy
            try:
                self.config.save()
            except OSError as error:
                log.warning("не удалось сохранить перенос настроек размытия: %s", error)

    def _effects_for(self, camera_id: str | None) -> StoredEffects:
        if not camera_id:
            return StoredEffects()
        stored = self.config.effects_for(camera_id)
        if stored is not None:
            return stored
        return StoredEffects()

    def effects_snapshot(self, camera_id: str | None = None) -> StoredEffects:
        target = camera_id if camera_id is not None else self.effects_camera_id()
        return self._effects_for(target)

    def _ensure_effects(self, camera_id: str) -> StoredEffects:
        stored = self.config.camera_effects.get(camera_id)
        if stored is None:
            current = self._effects_for(camera_id)
            stored = StoredEffects(
                blur_enabled=current.blur_enabled,
                blur_strength=current.blur_strength,
                blur_quality=current.blur_quality,
                blur_softness=current.blur_softness,
            )
            self.config.camera_effects[camera_id] = stored
        return stored

    def _materialize_primary_effects(self) -> None:
        primary_id = self.camera.id if self.camera is not None else self.config.camera
        if primary_id and primary_id not in self.config.camera_effects:
            self._ensure_effects(primary_id)

    def _blur_for(self, camera_id: str | None, notify: bool = False):
        effects = self._effects_for(camera_id)
        if not effects.blur_enabled:
            return None
        available, message = blur_available()
        if available:
            return BlurSettings(effects.blur_strength, effects.blur_quality, effects.blur_softness)
        if notify:
            self.show_message(_('Размытие недоступно: {}').format(message), error=True)
        return None

    def _launch_preview(
        self,
        camera: CameraDevice,
        plan: ModePlan,
        bitrate: int,
        kind: str,
        manual: bool,
        warning: str | None,
        generation: int,
        blur,
        front_camera: CameraDevice | None = None,
        front_mask: str = "none",
        front_mask_position: str | None = None,
        front_mask_size: int | None = None,
        front_blur: BlurSettings | None = None,
        screen_restore_token: str | None = None,
        previous_preview=None,
    ) -> None:
        cancel_event = threading.Event()
        previous_cancel = self._preview_cancel
        self._preview_cancel = cancel_event
        if previous_cancel is not None:
            previous_cancel.set()
        self._preview_error = None

        def on_pipeline_error(text: str) -> None:
            self._on_pipeline_error(text, generation)

        def work():
            if previous_preview is not None:
                try:
                    previous_preview.stop()
                except Exception as error:  # noqa: BLE001
                    log.warning("ошибка остановки предыдущего предпросмотра: %s", error)
            if cancel_event.is_set():
                raise PipelineError(_('не удалось запустить камеру'))
            kwargs = {
                "blur": blur,
                "on_error": on_pipeline_error,
                "on_frame": self._on_fallback_frame,
            }
            if front_camera is not None:
                kwargs["front_camera"] = front_camera
                kwargs["front_mask"] = front_mask
                kwargs["front_mask_position"] = front_mask_position
                kwargs["front_mask_size"] = front_mask_size
                kwargs["front_blur"] = front_blur
                if getattr(camera, "is_screen", False):
                    kwargs["front_width"] = self.config.screencast_camera_width
                    kwargs["front_height"] = self.config.screencast_camera_height
                    kwargs["front_fps"] = self.config.screencast_camera_fps
            screen_source_active = bool(getattr(camera, "is_screen", False)) or (
                front_camera is not None and getattr(front_camera, "is_screen", False)
            )
            if screen_source_active:
                kwargs["screen_restore_token"] = screen_restore_token
                kwargs["cancel_event"] = cancel_event
            preview = PreviewPipeline(camera, plan, **kwargs)
            if not screen_source_active:
                preview.cancel_event = cancel_event
            preview.start()
            return preview

        def done(result, error):
            is_current = (
                generation == self._camera_generation
                and self.camera is camera
                and self._preview_cancel is cancel_event
                and not self._closing
            )
            if not is_current:
                if result is not None:
                    self._stop_preview_async(result)
                if self._preview_cancel is cancel_event:
                    self._preview_cancel = None
                return
            self._preview_cancel = None
            pending_error = self._preview_error
            self._preview_error = None
            if error is None and pending_error is not None:
                error = PipelineError(pending_error)
                if result is not None:
                    self._stop_preview_async(result)
                    result = None
            self._busy = False
            self._busy_purpose = ""
            self._set_busy_ui(False)
            if error is not None:
                log.error("не удалось применить режим %s: %s", plan.label, error)
                self.preview = None
                self.plan = None
                self._last_plan = None
                self.picture.set_paintable(None)
                self.record_button.set_sensitive(False)
                self._sync_mode_controls(None)
                self.show_message(
                    _('Режим {} не применён: {}. Выберите другой доступный режим.').format(plan.label, error),
                    error=True,
                )
                if self.settings_window is not None:
                    self.settings_window.refresh()
                if getattr(camera, "is_screen", False) or (
                    front_camera is not None and getattr(front_camera, "is_screen", False)
                ):
                    GLib.idle_add(
                        self._recover_from_screen_error, camera, front_camera, generation
                    )
                if self._pending_profile is not None:
                    GLib.idle_add(self._apply_pending_profile)
                return
            preview = result
            actual = preview.actual_mode
            self.preview = preview
            self._remember_screen_restore_token(preview)
            self.plan = plan
            self._last_plan = plan
            self._last_bitrate = bitrate
            self.config.profile = normalize_profile(kind)
            self.config.profile_modified = manual
            self.config.width, self.config.height = plan.width, plan.height
            self.config.fps = plan.target_fps
            self.config.format = plan.format
            self.config.bitrate_kbps = bitrate
            if not (
                self._is_screen_camera(camera)
                and (
                    self.config.screencast_output_width is not None
                    or self.config.screencast_output_height is not None
                    or self.config.screencast_output_fps is not None
                )
            ):
                self.config.camera_profiles[camera.id] = StoredProfile(
                    kind=self.config.profile,
                    width=plan.width,
                    height=plan.height,
                    fps=plan.target_fps,
                    mjpeg=plan.mjpeg,
                    bitrate_kbps=bitrate,
                    format=plan.format,
                    manual=manual,
                )
            self.config.mode_profiles[self._current_mode_key()] = StoredProfile(
                kind=self.config.profile,
                width=plan.width,
                height=plan.height,
                fps=plan.target_fps,
                mjpeg=plan.mjpeg,
                bitrate_kbps=bitrate,
                format=plan.format,
                manual=manual,
            )
            self._set_preview_paintable(preview.paintable())
            if self._minimal:
                self._resize_to_minimal()
            else:
                self._apply_adaptive_state(self.get_width(), self.get_height())
            self.record_button.set_sensitive(True)
            self._sync_mode_controls(plan, actual)
            self._update_info_label()
            if warning:
                self.show_message(warning, error=True)
            else:
                self.show_message(_('{}: предпросмотр запущен').format(camera.name))
            self._save_config()
            if self.settings_window is not None:
                self.settings_window.refresh()
            if self._pending_profile is not None:
                GLib.idle_add(self._apply_pending_profile)

        self._run_async(work, done)

    def _sync_mode_controls(self, plan: ModePlan | None, actual=None) -> None:
        if not self._recording:
            self._update_idle_info()
            self._update_audio_indicator()

    def apply_manual_choice(self, width: int, height: int, fps: int, format: str) -> bool:
        camera = self.camera
        if camera is None:
            self.show_message(_('Сначала выберите камеру'), error=True)
            return False
        if self._recording or (self._busy and self._busy_purpose != "preview"):
            self.show_message(
                _('Во время записи или переключения режим камеры изменить нельзя — остановите запись.'),
                error=True,
            )
            self._sync_mode_controls(self.plan)
            return False
        try:
            plan = resolve_manual_mode(camera.modes, width, height, fps, format)
        except ModeSelectionError as error:
            self.show_message(str(error), error=True)
            self._sync_mode_controls(self.plan)
            return False
        kind = normalize_profile(self.config.profile)
        bitrate = max(100, min(20000, int(self.config.bitrate_kbps)))
        self._apply_plan(plan, bitrate, True, kind, _('Режим: {}').format(plan.label))
        return True

    def _apply_plan(self, plan: ModePlan, bitrate: int, manual: bool, kind: str, message: str) -> None:
        camera = self.camera
        if camera is None:
            return
        plan = self._apply_screencast_output_plan(camera, plan)
        if self._recording or (self._busy and self._busy_purpose != "preview"):
            self.show_message(
                _('Во время записи режим камеры изменить нельзя — остановите запись.'),
                error=True,
            )
            self._sync_mode_controls(self.plan)
            return
        self._camera_generation += 1
        generation = self._camera_generation
        previous_preview = self._detach_preview()
        self._busy = True
        self._busy_purpose = "preview"
        self._set_busy_ui(True, _('Переключение режима…'))
        front_camera = self._current_front_camera()
        screen_source_active = bool(getattr(camera, "is_screen", False)) or (
            front_camera is not None and getattr(front_camera, "is_screen", False)
        )
        self._launch_preview(
            camera,
            plan,
            bitrate,
            kind,
            manual,
            None,
            generation,
            self._blur_for(camera.id, notify=True),
            front_camera=front_camera,
            front_mask=self.config.front_mask,
            front_mask_position=(
                self.config.front_mask_position if front_camera is not None else None
            ),
            front_mask_size=(
                self.config.front_mask_size if front_camera is not None else None
            ),
            front_blur=self._blur_for(front_camera.id) if front_camera is not None else None,
            screen_restore_token=(
                self.config.screen_restore_token if screen_source_active else None
            ),
            previous_preview=previous_preview,
        )

    def _detach_preview(self):
        preview = self.preview
        self.preview = None
        self.picture.set_paintable(None)
        return preview

    def _stop_preview_async(self, preview=None) -> None:
        old = preview if preview is not None else self._detach_preview()
        if old is None:
            return

        def work():
            try:
                old.stop()
            except Exception as error:  # noqa: BLE001
                log.warning("ошибка остановки предпросмотра: %s", error)

        threading.Thread(target=work, name="camera-preview-stop", daemon=True).start()

    def _stop_preview(self, wait: bool = False) -> None:
        old = self._detach_preview()
        if old is None:
            return
        if wait:
            errors: list[Exception] = []

            def work():
                try:
                    old.stop()
                except Exception as error:  # noqa: BLE001
                    errors.append(error)

            thread = threading.Thread(target=work, name="camera-preview-stop", daemon=True)
            thread.start()
            thread.join(timeout=1.5)
            if errors:
                log.warning("ошибка остановки предпросмотра: %s", errors[0])
        else:
            self._stop_preview_async(old)

    def _set_preview_paintable(self, paintable) -> None:
        # Gtk.Picture не всегда перерисовывает новый paintable того же типа
        # (наблюдалось как чёрный кадр после смены pipeline). Сброс гарантирует
        # новый рендер при переходе предпросмотр ↔ запись.
        self.picture.set_paintable(None)
        if paintable is not None:
            self.picture.set_paintable(paintable)
        self.picture.queue_draw()

    def _on_fallback_frame(self, texture) -> None:
        self._set_preview_paintable(texture)

    def _on_pipeline_error(self, text: str, generation: int | None = None) -> None:
        if generation is not None and generation != self._camera_generation:
            return
        self.show_message(text, error=True)
        if self.recorder is not None:
            self._stop_recording()
            return
        if self._busy and self._busy_purpose == "preview":
            self._preview_error = text
            return
        old = self._detach_preview()
        self._stop_preview_async(old)
        camera = self.camera
        front = self._current_front_camera()
        self.plan = None
        self._sync_mode_controls(None)
        if camera is not None and (
            getattr(camera, "is_screen", False)
            or (front is not None and getattr(front, "is_screen", False))
        ):
            GLib.idle_add(
                self._recover_from_screen_error, camera, front, self._camera_generation
            )

    # --------------------------------------------------------------- encoders
    def _verify_encoders_async(self) -> None:
        def work():
            return encoders.verify_all()

        def done(result, error):
            if error is not None:
                log.warning("проверка кодировщиков не удалась: %s", error)
                self.encoders = encoders.detect()
            else:
                self.encoders = result or []
            good = [item for item in self.encoders if item.available and item.verified]
            if not good:
                self.show_message(_('Нет работоспособных кодировщиков H.264/H.265'), error=True)
                self.record_button.set_sensitive(False)
            if self.settings_window is not None:
                self.settings_window.refresh()

        self._run_async(work, done)

    def _discover_audio_async(self) -> None:
        if self._discovering_audio:
            return
        self._discovering_audio = True
        cameras = list(self.cameras)

        def work():
            return discover_audio(cameras)

        def done(result, error):
            self._discovering_audio = False
            self._audio_discovered = True
            if error is not None:
                log.warning("обнаружение аудио не удалось: %s", error)
                self._audio_discovery_error = str(error)
                self.audio_devices = []
            else:
                self._audio_discovery_error = None
                self.audio_devices = result or []
            self._refresh_audio_monitor()
            self._update_audio_indicator()
            if self.settings_window is not None:
                self.settings_window.refresh()

        self._run_async(work, done)

    def _selected_audio(self, notify: bool = True) -> AudioDevice | None:
        if not self.config.audio_enabled or not self.audio_devices:
            return None
        if self.config.audio_device:
            selected = next((item for item in self.audio_devices if item.id == self.config.audio_device), None)
            if selected is not None:
                return selected
            if notify:
                self.show_message(_('Выбранный микрофон не найден, используется другой'), error=True)
        if self.camera is not None:
            linked = next((item for item in self.audio_devices if item.linked_camera == self.camera.id), None)
            if linked is not None:
                return linked
        return self.audio_devices[0]

    # -------------------------------------------------------------- recording
    @property
    def recording(self) -> bool:
        return self._recording

    def toggle_recording(self) -> None:
        if self._countdown_remaining > 0:
            self._cancel_countdown()
            return
        if self._busy:
            return
        if self.recorder is not None:
            self._stop_recording()
        else:
            self._start_recording()

    def _begin_countdown(self, seconds: int) -> None:
        self._countdown_remaining = max(1, int(seconds))
        self.record_button.set_tooltip_text(_('Отменить запись'))
        self.show_message(
            _('Запись начнётся через {} с…').format(self._countdown_remaining)
        )
        if self._countdown_source_id:
            GLib.source_remove(self._countdown_source_id)
            self._countdown_source_id = 0
        self._countdown_source_id = GLib.timeout_add(1000, self._countdown_tick)

    def _countdown_tick(self) -> bool:
        if self._closing or self._countdown_remaining <= 0:
            self._countdown_source_id = 0
            self._countdown_remaining = 0
            self.record_button.set_tooltip_text(_('Начать запись'))
            return False
        self._countdown_remaining -= 1
        if self._countdown_remaining > 0:
            self.show_message(
                _('Запись начнётся через {} с…').format(self._countdown_remaining)
            )
            return True
        self._countdown_source_id = 0
        self._countdown_remaining = 0
        self.record_button.set_tooltip_text(_('Начать запись'))
        self._start_recording(_countdown_done=True)
        return False

    def _cancel_countdown(self) -> None:
        if self._countdown_source_id:
            GLib.source_remove(self._countdown_source_id)
            self._countdown_source_id = 0
        self._countdown_remaining = 0
        self.record_button.set_tooltip_text(_('Начать запись'))
        self.show_message(_('Запись отменена'))

    def _start_recording(self, _countdown_done: bool = False) -> None:
        if self.preview is None or self.camera is None or self.plan is None:
            self.show_message(_('Сначала выберите камеру'), error=True)
            return
        if not _countdown_done and self._is_screencast_mode():
            seconds = int(getattr(self.config, "screencast_countdown_seconds", 0) or 0)
            if seconds > 0:
                self._begin_countdown(seconds)
                return
        self._busy = True
        self._busy_purpose = "recording"
        self._set_busy_ui(True, _('Подготовка записи…'))
        camera = self.camera
        plan = self.plan
        encoder_pref = self.config.encoder
        bitrate = self.config.bitrate_kbps
        output_dir = Path(self.config.output_dir).expanduser()
        audio = self._selected_audio()
        gain = self.config.mic_gain
        profile_kind = normalize_profile(self.config.profile)
        requested_codec = self.config.video_codec
        requested_container = self.config.container
        requested_audio_codec = self.config.audio_codec
        audio_bitrate = self.config.audio_bitrate_kbps
        dual_pair = self.dual_active_pair()
        if dual_pair is not None and (
            dual_pair[0].id != camera.id or dual_pair[0].path != camera.path
        ):
            dual_pair = None
        front_camera = dual_pair[1] if dual_pair is not None else None
        front_mask = normalize_mask(self.config.front_mask) if front_camera is not None else "none"
        front_mask_position = (
            normalize_mask_position(self.config.front_mask_position)
            if front_camera is not None
            else None
        )
        front_mask_size = (
            normalize_mask_size(self.config.front_mask_size)
            if front_camera is not None
            else None
        )
        blur = self._blur_for(camera.id)
        front_blur = (
            self._blur_for(front_camera.id) if front_camera is not None else None
        )
        screen_source_active = bool(getattr(camera, "is_screen", False)) or (
            front_camera is not None and getattr(front_camera, "is_screen", False)
        )

        # Полный граф записи собирается отдельно: mp4mux получает caps обеих
        # ветвей до PLAYING, а предпросмотр входит в тот же граф через tee.
        previous_preview = self._detach_preview()

        old_monitor = self._take_audio_monitor()

        def work():
            warnings: list[str] = []
            if previous_preview is not None:
                try:
                    previous_preview.stop()
                except Exception as error:  # noqa: BLE001
                    log.warning("ошибка остановки предпросмотра перед записью: %s", error)
            if old_monitor is not None:
                try:
                    old_monitor.stop()
                except Exception:  # noqa: BLE001
                    log.debug("не удалось остановить монитор уровня", exc_info=True)
            audio_requested = audio is not None
            resolution = compatibility.resolve_compatibility(
                requested_container,
                requested_codec,
                requested_audio_codec if audio_requested else None,
                profile=profile_kind,
                encoder=encoder_pref,
            )
            if not resolution.ok:
                raise RecordingPipelineError(
                    resolution.reason or _('Нет совместимой комбинации контейнера и кодеков GStreamer')
                )
            if resolution.warning:
                warnings.append(resolution.warning)
            codec = resolution.video_codec
            info = encoders.select_codec(codec, encoder_pref)
            container = encoders.container_spec(resolution.container)
            audio_device = audio
            audio_codec = resolution.audio_codec or requested_audio_codec
            audio_error = None
            if audio_device is not None:
                ok, message = probe_audio(audio_device)
                if not ok:
                    warnings.append(_('Микрофон недоступен ({}); запись без звука').format(message))
                    audio_error = message
                    audio_device = None
            options = SessionOptions(
                encoder=info,
                bitrate_kbps=bitrate,
                output_dir=output_dir,
                audio_device=audio_device,
                audio_gain=gain,
                blur=blur,
                container=container.key,
                audio_codec=audio_codec,
                audio_bitrate_kbps=audio_bitrate,
                front_camera=front_camera,
                front_mask=front_mask,
                front_mask_position=front_mask_position,
                front_mask_size=front_mask_size,
                front_blur=front_blur,
                front_width=(
                    self.config.screencast_camera_width
                    if front_camera is not None and getattr(camera, "is_screen", False)
                    else None
                ),
                front_height=(
                    self.config.screencast_camera_height
                    if front_camera is not None and getattr(camera, "is_screen", False)
                    else None
                ),
                front_fps=(
                    self.config.screencast_camera_fps
                    if front_camera is not None and getattr(camera, "is_screen", False)
                    else None
                ),
                screen_restore_token=(
                    self.config.screen_restore_token if screen_source_active else None
                ),
            )
            session = RecordingPipeline(camera, plan, options, on_error=self._on_pipeline_error)
            session.start()
            meta = {
                "codec": info.codec,
                "encoder": info.factory,
                "container": container.title,
                "container_title": container.title,
                "container_extension": container.extension,
                "audio": bool(session.audio_active),
                "audio_codec": audio_codec if session.audio_active else None,
                "audio_error": audio_error,
                "plan": plan,
                "bitrate_kbps": bitrate,
                "dual": bool(front_camera),
                "gif_export": bool(
                    self._is_screencast_mode()
                    and getattr(self.config, "screencast_gif_export", False)
                ),
                "gif_fps": int(getattr(self.config, "screencast_gif_fps", 12) or 12),
            }
            return session, "; ".join(warnings) if warnings else None, meta

        def done(result, error):
            self._busy = False
            self._busy_purpose = ""
            if error is not None:
                self._set_busy_ui(False)
                self.show_message(_('Запись не началась: {}').format(error), error=True)
                if screen_source_active:
                    GLib.idle_add(
                        self._recover_from_screen_error,
                        camera,
                        front_camera,
                        self._camera_generation,
                    )
                elif self.camera is not None:
                    self._start_camera(self.camera)
                return
            session, warning, meta = result
            self.recorder = session
            self.preview = session
            self._recording = True
            if self._remember_screen_restore_token(session):
                self._save_config()
            self._recording_meta = meta
            self._mic_activity = False
            self._mic_active_until = 0.0
            session.level_callback = self._on_level
            self._set_preview_paintable(session.paintable())
            self._set_busy_ui(False)
            self._update_recording_ui(True)
            self._update_recording_info(0.0)
            if warning is None and session.audio_error:
                warning = _('Звук недоступен ({}); запись без звука').format(session.audio_error)
            if warning:
                self.show_message(warning, error=True)
            else:
                self.show_message(_('Запись: {}').format(session.output_path.name))
            if self.settings_window is not None:
                self.settings_window.refresh()

        self._run_async(work, done)

    def _stop_recording(self, after=None, quit_after: bool = False) -> None:
        recorder = self.recorder
        if recorder is None:
            if after is not None:
                after()
            return
        self._busy = True
        self._busy_purpose = "recording"
        self._set_busy_ui(True, _('Остановка записи…'))

        def work():
            return recorder.stop()

        def done(result, error):
            self.recorder = None
            self.preview = None
            self._recording = False
            self._busy = False
            self._busy_purpose = ""
            self._set_busy_ui(False)
            self._update_recording_ui(False)
            self._reset_audio_level(update=False)
            self._update_audio_indicator()
            if not quit_after:
                self._refresh_audio_monitor()
            if error is not None:
                self.show_message(_('Ошибка остановки записи: {}').format(error), error=True)
            elif result is not None:
                self.show_save_notification(str(result))
                log.info("пользователю доступен файл: %s", result)
                if (
                    not quit_after
                    and bool((self._recording_meta or {}).get("gif_export"))
                ):
                    self._export_gif_async(
                        Path(result),
                        int((self._recording_meta or {}).get("gif_fps", 12) or 12),
                    )
            if self.settings_window is not None:
                self.settings_window.refresh()
            if quit_after:
                self._shutdown()
            elif after is not None:
                after()
            elif self.camera is not None:
                self._start_camera(self.camera)

        self._run_async(work, done)

    def _export_gif_async(self, video_path: Path, fps: int = 12) -> None:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.show_message(_('Экспорт GIF недоступен: не найден ffmpeg'), error=True)
            return
        output = video_path.with_suffix(".gif")
        try:
            if output.exists():
                output = unique_path(video_path.parent, output.name)
        except OSError:
            pass
        self.show_message(_('Экспорт GIF…'))
        rate = max(5, min(30, int(fps or 12)))
        filter_complex = (
            f"fps={rate},scale=720:-1:flags=lanczos,split[s0][s1];"
            "[s0]palettegen=max_colors=256[p];"
            "[s1][p]paletteuse=dither=bayer:bayer_scale=5"
        )

        def work():
            completed = subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(video_path),
                    "-filter_complex",
                    filter_complex,
                    str(output),
                ],
                capture_output=True,
                text=True,
            )
            if completed.returncode != 0 or not output.is_file():
                lines = (completed.stderr or "").strip().splitlines()
                detail = lines[-1] if lines else f"ffmpeg код {completed.returncode}"
                raise RuntimeError(detail)
            return output

        def done(result, error):
            if error is not None:
                self.show_message(
                    _('Не удалось экспортировать GIF: {}').format(error),
                    error=True,
                )
                return
            log.info("GIF создан: %s", result)
            self.show_save_notification(str(result))

        self._run_async(work, done)

    def _update_recording_ui(self, recording: bool) -> None:
        if self._tray is not None:
            self._tray.set_recording(recording)
        self.indicator.set_visible(recording)
        if not recording:
            self.indicator.set_label("●")
        self.minimal_panel.set_recording(recording, self.recorder.elapsed if self.recorder else 0)
        self.camera_dropdown.set_sensitive(not recording and not self._busy)
        if recording:
            self.record_button.add_css_class("recording")
            self.record_button.set_label("■")
            self.record_button.set_tooltip_text(_('Остановить запись'))
            self._update_recording_info(self.recorder.elapsed if self.recorder else 0.0)
        else:
            self.record_button.remove_css_class("recording")
            self.record_button.set_label("●")
            self.record_button.set_tooltip_text(_('Начать запись'))
            self._update_idle_info()
        self._update_mode_buttons()
        self._update_audio_indicator()

    def _set_busy_ui(self, busy: bool, message: str | None = None) -> None:
        self.record_button.set_sensitive(not busy)
        self.minimal_panel.set_busy(busy)
        allow_navigation = busy and self._busy_purpose == "preview"
        self.camera_dropdown.set_sensitive(
            not self._recording and (not busy or allow_navigation)
        )
        self.settings_button.set_sensitive(not busy or allow_navigation)
        self._update_mode_buttons()
        if message:
            self.show_message(message)

    def _tick(self) -> bool:
        preview = self.preview
        for worker in (
            getattr(preview, "worker", None),
            getattr(preview, "front_worker", None),
        ):
            if worker is not None and worker.error:
                self.note_blur_runtime_error(str(worker.error))
                break
        if self.recorder is not None:
            elapsed = self.recorder.elapsed
            self.minimal_panel.set_recording(True, elapsed)
            self._update_recording_info(elapsed)
        self._expire_audio_level()
        self._update_audio_indicator()
        self._update_info_label()
        return True

    @staticmethod
    def _codec_label(codec: str | None) -> str:
        return {
            "h264": "H.264",
            "hevc": "H.265 (HEVC)",
            "vp9": "VP9",
            "av1": "AV1",
            "auto": _('авто'),
        }.get(str(codec or "").lower(), str(codec or "—"))

    def _resolved_codec_for_info(self) -> str:
        try:
            return encoders.resolve_codec(self.config.video_codec, normalize_profile(self.config.profile))
        except Exception:  # noqa: BLE001 - информационный блок не должен падать
            return self.config.video_codec or "auto"

    def _update_idle_info(self) -> None:
        self._update_info_label()

    def _update_recording_info(self, elapsed: float) -> None:
        if self.recorder is None:
            self.indicator.set_label("●")
            self._update_idle_info()
            return
        self.indicator.set_label(f"● {format_duration(elapsed)}")
        self._update_info_label(elapsed=elapsed)

    def _update_audio_indicator(self) -> None:
        state, tooltip = mic_state(
            audio_enabled=bool(self.config.audio_enabled),
            recording=self._recording,
            recording_audio=bool((self._recording_meta or {}).get("audio")),
            recording_error=(self._recording_meta or {}).get("audio_error"),
            audio_discovered=self._audio_discovered,
            audio_devices=self.audio_devices,
            audio_discovery_error=self._audio_discovery_error,
            monitor_error=self._audio_monitor_error,
            activity=self._mic_activity,
        )
        apply_mic_state(self.mic_icon, state, tooltip)
        self.minimal_panel.set_audio_state(state, tooltip)
        self._update_info_label()

    def _reset_audio_level(self, update: bool = True) -> None:
        self._level_smoothed = 0.0
        self._last_peak_db = -60.0
        self._level_updated_at = 0.0
        self._mic_activity = False
        self._mic_active_until = 0.0
        if update and self.settings_window is not None:
            self.settings_window.update_level(0.0, -60.0)

    def _expire_audio_level(self) -> None:
        now = time.monotonic()
        if self._level_updated_at and now - self._level_updated_at > 0.8:
            self._reset_audio_level(update=False)
            if self.settings_window is not None:
                self.settings_window.update_level(0.0, -60.0)
        active = bool(
            self.config.audio_enabled
            and self._mic_active_until > now
            and (self._recording or self._audio_monitor is not None)
        )
        self._mic_activity = active

    def _take_audio_monitor(self):
        self._audio_monitor_generation += 1
        monitor = self._audio_monitor
        self._audio_monitor = None
        self._audio_monitor_target = None
        self._audio_monitor_error = None
        return monitor

    def _refresh_audio_monitor(self) -> None:
        if self._closing or self._recording:
            return
        want = bool(
            self.config.audio_enabled
            and not self._recording
            and self._audio_discovered
            and self.audio_devices
        )
        device = self._selected_audio(notify=False) if want else None
        if device is None:
            old = self._take_audio_monitor()
            if old is not None:
                self._run_async(old.stop, lambda *_args: None)
            self._reset_audio_level(update=True)
            self._update_audio_indicator()
            return
        target = (device.id, int(self.config.mic_gain))
        current = self._audio_monitor
        if (
            current is not None
            and self._audio_monitor_target is not None
            and self._audio_monitor_target[0] == target[0]
            and current.active
            and self._audio_monitor_error is None
        ):
            if self._audio_monitor_target[1] != target[1]:
                current.set_gain(target[1])
                self._audio_monitor_target = target
            return
        old = self._take_audio_monitor()
        generation = self._audio_monitor_generation
        self._audio_monitor_target = target
        self._audio_monitor_error = None
        self._reset_audio_level(update=False)
        gain = target[1]

        def on_level(peaks, rms, gen=generation):
            if gen == self._audio_monitor_generation:
                GLib.idle_add(self._on_monitor_level, gen, peaks, rms)

        def on_error(message, gen=generation):
            GLib.idle_add(self._on_audio_monitor_error, gen, message)

        def work():
            if old is not None:
                try:
                    old.stop()
                except Exception:  # noqa: BLE001
                    log.debug("ошибка остановки монитора уровня", exc_info=True)
            monitor = AudioLevelMonitor(
                device, gain, on_level=on_level, on_error=on_error
            )
            monitor.start()
            return monitor

        def done(result, error):
            if generation != self._audio_monitor_generation or error is not None:
                if result is not None:
                    try:
                        result.stop()
                    except Exception:  # noqa: BLE001
                        pass
                if error is not None and generation == self._audio_monitor_generation:
                    self._audio_monitor_error = str(error)
                    self._reset_audio_level(update=True)
                    self._update_audio_indicator()
                    log.warning("монитор уровня недоступен: %s", error)
                return
            self._audio_monitor = result
            self._audio_monitor_error = None
            self._update_audio_indicator()

        self._run_async(work, done)

    def _on_monitor_level(self, generation: int, peaks, rms) -> bool:
        if generation != self._audio_monitor_generation or self._recording:
            return False
        return self._update_level(peaks, rms)

    def _on_audio_monitor_error(self, generation: int, message: str) -> bool:
        if generation != self._audio_monitor_generation or self._recording:
            return False
        self._audio_monitor_error = message
        self._reset_audio_level(update=True)
        self._update_audio_indicator()
        log.warning("ошибка монитора уровня: %s", message)
        return False

    def _on_level(self, peaks: list[float]) -> None:
        GLib.idle_add(self._update_level, peaks)

    @staticmethod
    def _finite_levels(values) -> list[float]:
        result: list[float] = []
        if isinstance(values, (int, float)):
            values = [values]
        for value in values or ():
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if number == number and abs(number) != float("inf"):
                result.append(number)
        return result

    def _update_level(self, peaks: list[float], rms=None) -> bool:
        peak_values = self._finite_levels(peaks)
        peak_db = max(peak_values) if peak_values else -60.0
        source_values = self._finite_levels(rms) if rms else peak_values
        amplitude = peaks_to_amplitude(source_values)
        self._last_peak_db = peak_db
        self._level_updated_at = time.monotonic()
        self._level_smoothed = 0.65 * self._level_smoothed + 0.35 * amplitude
        now = self._level_updated_at
        active_source = bool(self._recording or self._audio_monitor is not None)
        if self.config.audio_enabled and active_source and amplitude >= 0.01:
            self._mic_active_until = now + 0.5
        self._mic_activity = bool(
            self.config.audio_enabled
            and active_source
            and now <= self._mic_active_until
        )
        if self.settings_window is not None:
            self.settings_window.update_level(self._level_smoothed, peak_db)
        self._update_audio_indicator()
        return False

    # ------------------------------------------------- stream information block
    def _on_main_mapped(self, *_args) -> None:
        self._apply_stream_info_visibility()

    def _on_window_resized(self, *_args) -> None:
        self._apply_adaptive_state(self.get_width(), self.get_height())

    def _update_info_label(self, elapsed: float | None = None) -> None:
        label = getattr(self, "recording_info_label", None)
        if label is None:
            return
        label.set_text(self._stream_info_text(elapsed=elapsed))

    def _stream_info_text(self, elapsed: float | None = None) -> str:
        camera_name = self.camera.name if self.camera is not None else "—"
        preview = self.preview
        actual = getattr(preview, "actual_mode", None) if preview is not None else None
        if actual is not None:
            fps = f"{actual.fps:g}" if actual.fps > 0 else "—"
            stream = f"{actual.width}×{actual.height} · {fps} FPS · {actual.format}"
            caps = getattr(preview, "negotiated_caps_text", None) or "—"
        else:
            stream = "—"
            caps = "—"
        meta = self._recording_meta or {}
        recording = self._recording and self.recorder is not None
        if recording:
            codec = self._codec_label(meta.get("codec") or self._resolved_codec_for_info())
            container = str(meta.get("container_title") or meta.get("container") or "—")
            extension = str(meta.get("container_extension") or "—")
            current_elapsed = self.recorder.elapsed if elapsed is None else elapsed
            size = 0
            try:
                part = getattr(self.recorder, "part_path", None)
                if part is not None and part.exists():
                    size = part.stat().st_size
            except OSError:
                size = 0
            actual_kbps = (
                size * 8.0 / current_elapsed / 1000.0
                if current_elapsed > 0.4 and size > 0
                else 0.0
            )
            size_text = human_bytes(size) if size > 0 else _('0 Б')
            time_text = format_duration(current_elapsed)
            bitrate_text = _('{:.0f} Кбит/с').format(actual_kbps) if actual_kbps > 0 else "—"
            if meta.get("audio"):
                audio_text = _('вкл ({})').format(str(meta.get('audio_codec') or self.config.audio_codec).upper())
            elif meta.get("audio_error"):
                audio_text = _('ошибка: {}').format(meta.get('audio_error'))
            else:
                audio_text = _('выкл')
        else:
            spec = encoders.container_spec(self.config.container)
            codec = self._codec_label(self._resolved_codec_for_info())
            container = spec.title
            extension = spec.extension
            size_text = "—"
            time_text = "—"
            bitrate_text = "—"
            if self.config.audio_enabled:
                if self._audio_discovered and not self.audio_devices:
                    audio_text = f"ошибка: {self._audio_discovery_error or _('микрофон не найден')}"
                else:
                    audio_text = _('вкл ({})').format(str(self.config.audio_codec).upper())
            else:
                audio_text = _('выкл')
        state = self._adaptive_state
        lines = []
        if state in ("large", "medium", "compact"):
            lines.append(_('Камера: {}').format(camera_name))
        lines.append(_('Поток: {}').format(stream))
        if state in ("large", "medium"):
            lines.append(f"Caps: {caps}")
        lines.extend(
            [
                _('Кодек: {} · {} (.{})').format(codec, container, extension),
                _('Файл: {} · Время: {} · Битрейт: {}').format(size_text, time_text, bitrate_text),
                _('Звук: {}').format(audio_text),
            ]
        )
        return "\n".join(lines)

    def _apply_stream_info_visibility(self) -> None:
        visible = bool(self.config.show_stream_info) and not self._closing
        self.info_panel.set_visible(visible)
        if visible:
            self._update_info_label()

    def set_show_stream_info(self, enabled: bool) -> None:
        self.config.show_stream_info = bool(enabled)
        self._apply_stream_info_visibility()
        self._save_config()
        self._refresh_settings()

    # --------------------------------------------------------------- settings
    def open_settings(self) -> None:
        # Состояние зависимостей могло измениться после запуска (например,
        # появился каталог vendor или модель): не показываем устаревший кэш.
        self._blur_cache = None
        self._reconcile_media_selection(notify=False)
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self)
            self.settings_window.connect("destroy", self._on_settings_destroyed)
        self.settings_window.refresh()
        self.settings_window.present()

    def open_output_folder(self) -> bool:
        folder = Path(self.config.output_dir).expanduser()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            folder = folder.resolve()
            uri = folder.as_uri()
            from gi.repository import Gio

            errors: list[Exception] = []
            # На ALT/GNOME GIO-ассоциация inode/directory может вернуть True
            # из launch_uris, не открыв окно файлового менеджера. Поэтому
            # сначала используем проверенный системный xdg-open/gio open,
            # а GIO оставляем как резервный вариант.
            candidates = []
            for command, fallback in (
                ("xdg-open", "/usr/bin/xdg-open"),
                ("gio", "/usr/bin/gio"),
            ):
                executable = shutil.which(command)
                if not executable and Path(fallback).is_file():
                    executable = fallback
                if executable:
                    candidates.append((command, executable))
            for command, executable in candidates:
                arguments = [executable, "open", str(folder)] if command == "gio" else [executable, str(folder)]
                try:
                    subprocess.Popen(
                        arguments,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    return True
                except Exception as error:  # noqa: BLE001
                    errors.append(error)
            directory_app = Gio.AppInfo.get_default_for_type("inode/directory", False)
            if directory_app is not None:
                try:
                    if directory_app.launch_uris([uri], None):
                        return True
                except Exception as error:  # noqa: BLE001
                    errors.append(error)
            try:
                if Gio.AppInfo.launch_default_for_uri(uri, None):
                    return True
            except Exception as error:  # noqa: BLE001
                errors.append(error)
            raise OSError(
                errors[-1] if errors else _('не найдено приложение для открытия папок')
            )
        except Exception as error:  # noqa: BLE001
            log.warning("не удалось открыть папку сохранения: %s", error)
            self.show_message(
                _('Не удалось открыть папку сохранения: {}').format(error),
                error=True,
            )
            return False

    def _on_settings_destroyed(self, _window) -> None:
        self.settings_window = None
        # После закрытия модального окна GTK возвращает фокус последней
        # нажатой кнопке (например, «Настройки»), и «Пробел» снова
        # активирует её вместо запуска/остановки записи.
        self._restore_main_focus()
        GLib.idle_add(self._restore_main_focus)

    def _restore_main_focus(self) -> bool:
        if getattr(self, "_closing", False):
            return False
        self._space_pressed = False
        try:
            self.set_focus(None)
        except Exception:  # noqa: BLE001 - сброс фокуса не должен ломать закрытие
            log.debug("не удалось сбросить фокус главного окна", exc_info=True)
        return False

    def _save_config(self) -> None:
        try:
            self.config.save()
        except OSError as error:
            log.error("не удалось сохранить настройки: %s", error)
            self.show_message(_('Не удалось сохранить настройки: {}').format(error), error=True)
        if not self._recording and hasattr(self, "recording_info_label"):
            self._update_idle_info()
            self._update_audio_indicator()
        self._update_info_label()

    def _remember_profile(self, camera: CameraDevice, plan: ModePlan, bitrate: int) -> None:
        self.config.camera_profiles[camera.id] = StoredProfile(
            kind=normalize_profile(self.config.profile),
            width=plan.width,
            height=plan.height,
            fps=plan.target_fps,
            mjpeg=plan.mjpeg,
            bitrate_kbps=bitrate,
            format=plan.format,
            manual=self.config.profile_modified,
        )

    def _start_focus(self, camera: CameraDevice) -> None:
        self._stop_focus_worker()
        self._focus_pending = False
        self._focus_user_value = None
        if getattr(camera, "is_screen", False):
            camera.focus = FocusCapabilities()
            return
        worker = FocusWorker(camera.path)
        self.focus_worker = worker
        camera.focus = FocusCapabilities()
        worker.read(lambda capabilities, error: self._on_focus_read(camera, worker, capabilities, error))

    def _stop_focus_worker(self) -> None:
        if self._manual_timer:
            GLib.source_remove(self._manual_timer)
            self._manual_timer = 0
        self._pending_manual_percent = None
        self._pending_manual_value = None
        self._focus_pending = False
        self._focus_user_value = None
        if self.focus_worker is not None:
            self.focus_worker.close()
            self.focus_worker = None

    def _refresh_settings(self) -> None:
        self._update_mode_buttons()
        if self.settings_window is not None:
            self.settings_window.refresh()

    def _on_focus_read(self, camera, worker, capabilities, error) -> None:
        if self.focus_worker is not worker or self.camera is not camera:
            return
        if error is not None:
            log.warning("не удалось прочитать управление фокусом: %s", error)
            camera.focus = FocusCapabilities(error=str(error))
            self.show_message(_('Фокус: {}').format(error), error=True)
            self._refresh_settings()
            return
        camera.focus = capabilities
        stored = self.config.focus_for(camera.id)
        if stored is not None and capabilities.supported:
            worker.apply(stored, lambda result, exc: self._on_focus_apply_done(camera, worker, result, exc))
        else:
            self._refresh_settings()

    def _on_focus_apply_done(self, camera, worker, capabilities, error) -> None:
        if self.focus_worker is not worker or self.camera is not camera:
            return
        if error is not None:
            log.warning("фокус не применён: %s", error)
            self.show_message(_('Фокус: {}').format(error), error=True)
        elif capabilities is not None:
            camera.focus = capabilities
        self._refresh_settings()

    def set_focus_auto(self, enabled: bool) -> None:
        worker = self.focus_worker
        camera = self.camera
        if worker is None or camera is None:
            return
        self._focus_pending = False
        self._focus_user_value = None
        worker.set_auto(
            enabled,
            lambda capabilities, error: self._on_focus_auto_done(camera, worker, enabled, capabilities, error),
        )

    def _on_focus_auto_done(self, camera, worker, enabled, capabilities, error) -> None:
        if self.focus_worker is not worker or self.camera is not camera:
            return
        if error is not None:
            self.show_message(_('Не удалось изменить автофокус: {}').format(error), error=True)
            self._refresh_settings()
            return
        if capabilities is not None:
            camera.focus = capabilities
        self.config.focus[camera.id] = StoredFocus(
            auto=enabled,
            absolute=camera.focus.absolute_value,
        )
        self._save_config()
        self._refresh_settings()

    def focus_display_value(self) -> int | None:
        """Значение для ползунка: выбранное пользователем, пока запрос в работе."""
        if self._focus_pending and self._focus_user_value is not None:
            return self._focus_user_value
        if self.camera is not None:
            return self.camera.focus.absolute_value
        return None

    def set_focus_manual_value(self, value: float) -> None:
        """Ручной фокус в абсолютных единицах V4L2 (например, 100..800)."""
        if self.focus_worker is None or self.camera is None:
            return
        control = self.camera.focus.absolute
        if control is None:
            return
        raw = int(round(float(value)))
        self._focus_pending = True
        self._focus_user_value = max(control.minimum, min(control.maximum, raw))
        self._pending_manual_value = self._focus_user_value
        if not self._manual_timer:
            self._manual_timer = GLib.timeout_add(90, self._flush_manual_focus)

    def set_focus_manual_percent(self, percent: float) -> None:
        """Совместимый вызов: процент диапазона переводится в абсолютное значение."""
        if self.camera is None or self.camera.focus.absolute is None:
            return
        value = self.camera.focus.absolute.value_for_percent(float(percent))
        self.set_focus_manual_value(value)

    def _flush_manual_focus(self) -> bool:
        self._manual_timer = 0
        worker = self.focus_worker
        camera = self.camera
        target = self._pending_manual_value
        self._pending_manual_value = None
        if worker is None or camera is None or target is None:
            return False
        worker.set_manual_value(
            target,
            lambda capabilities, error: self._on_focus_manual_done(
                camera, worker, target, capabilities, error
            ),
        )
        return False

    def _on_focus_manual_done(self, camera, worker, requested, capabilities, error) -> None:
        if self.focus_worker is not worker or self.camera is not camera:
            return
        if self._focus_user_value is not None and requested != self._focus_user_value:
            # Более новый выбор уже поставлен в очередь; старый ответ не трогает UI.
            return
        self._focus_pending = False
        if error is not None:
            self._focus_user_value = None
            self.show_message(_('Не удалось изменить фокус: {}').format(error), error=True)
            self._refresh_settings()
            return
        if capabilities is not None:
            camera.focus = capabilities
        actual = camera.focus.absolute_value
        if actual is None:
            self.show_message(
                _('Фокус: камера не сообщила установленное значение'), error=True
            )
        elif requested is not None and int(actual) != int(requested):
            self.show_message(
                _('Фокус: камера установила {} вместо {}').format(actual, requested), error=True
            )
        self._focus_user_value = None
        self.config.focus[camera.id] = StoredFocus(auto=False, absolute=actual)
        self._save_config()
        self._refresh_settings()

    def set_profile(self, key: str) -> None:
        key = normalize_profile(key)
        if self._recording or self.recorder is not None or self._busy_purpose == "recording":
            self.show_message(
                _('Во время записи профиль изменить нельзя — остановите запись.'), error=True
            )
            self._sync_mode_controls(self.plan)
            self._refresh_settings()
            return
        if self._busy:
            # Переключение предпросмотра уже выполняется: сохраняем последний
            # выбор и применим его после завершения текущей операции.
            self._pending_profile = key
            return
        self._pending_profile = None
        if self.camera is not None:
            try:
                plan, bitrate = build_plan(key, list(self.camera.modes))
            except (ModeSelectionError, ValueError) as error:
                self.show_message(str(error), error=True)
                self._sync_mode_controls(self.plan)
                return
            self._apply_plan(plan, bitrate, False, key, _('Профиль: {}').format(profile_title(key)))
            return
        self.config.defaults_for_profile(key)
        self._save_config()
        self._sync_mode_controls(self.plan)
        self._refresh_settings()

    def _apply_pending_profile(self) -> bool:
        key = self._pending_profile
        self._pending_profile = None
        if key is None or self._closing:
            return False
        self.set_profile(key)
        return False

    def _reject_setting_during_recording(self, label: str) -> bool:
        if self._recording or self._busy:
            self.show_message(
                _('Во время записи нельзя изменить {} — остановите запись.').format(label), error=True
            )
            self._refresh_settings()
            return True
        return False

    def _mark_profile_modified(self) -> None:
        self.config.profile_modified = True
        camera = self.camera
        if camera is not None:
            stored = self.config.camera_profiles.get(camera.id)
            if stored is not None:
                stored.bitrate_kbps = self.config.bitrate_kbps
                stored.manual = True

    def set_bitrate_kbps(self, value: int) -> None:
        if self._reject_setting_during_recording(_('видеобитрейт')):
            return
        self.config.bitrate_kbps = max(100, min(20000, int(value)))
        self._mark_profile_modified()
        self._last_bitrate = self.config.bitrate_kbps
        self._save_config()
        self._sync_mode_controls(self.plan, getattr(self.preview, "actual_mode", None))
        self._refresh_settings()

    def _compat_profile(self) -> str:
        return normalize_profile(self.config.profile)

    def _available_containers_for(self, codec: str) -> tuple[str, ...]:
        containers = compatibility.available_containers(
            codec, profile=self._compat_profile(), encoder=self.config.encoder
        )
        if not containers and self.config.encoder != "auto":
            containers = compatibility.available_containers(
                codec, profile=self._compat_profile(), encoder="auto"
            )
        return containers

    def _adjust_audio_codec(self, notify: bool = True) -> bool:
        container = self.config.container
        result = compatibility.resolve_audio(container, self.config.audio_codec)
        if result.ok and result.audio_codec:
            if result.audio_codec != self.config.audio_codec:
                self.config.audio_codec = result.audio_codec
                if notify and result.warning:
                    self.show_message(result.warning)
            return True
        available = compatibility.available_audio_codecs(container)
        if len(available) == 1:
            self.config.audio_codec = available[0]
            if notify:
                self.show_message(
                    _('Для контейнера {} выбран аудиокодек {}').format(encoders.container_spec(container).title, available[0].upper())
                )
            return True
        self.show_message(
            result.reason or _('Нет доступного аудиокодека для {}').format(encoders.container_spec(container).title),
            error=True,
        )
        return False

    def _reconcile_media_selection(self, notify: bool = True) -> bool:
        """Приводит сохранённую комбинацию контейнера и кодеков к допустимой."""
        profile = self._compat_profile()
        result = compatibility.resolve_compatibility(
            self.config.container,
            self.config.video_codec,
            self.config.audio_codec,
            profile=profile,
            encoder=self.config.encoder,
        )
        if not result.ok:
            result = compatibility.resolve_compatibility(
                self.config.container,
                self.config.video_codec,
                self.config.audio_codec,
                profile=profile,
                encoder="auto",
            )
            if result.ok:
                self.config.encoder = "auto"
        if not result.ok:
            result = compatibility.resolve_compatibility(
                "auto", "auto", "auto", profile=profile, encoder="auto"
            )
            if result.ok:
                self.config.encoder = "auto"
        if not result.ok:
            if notify:
                self.show_message(
                    result.reason or _('Нет доступной комбинации контейнера и кодеков GStreamer'),
                    error=True,
                )
            return False
        changed = False
        if result.container and result.container != self.config.container:
            self.config.container = result.container
            changed = True
        if self.config.video_codec != "auto" and result.video_codec:
            if result.video_codec != self.config.video_codec:
                self.config.video_codec = result.video_codec
                changed = True
        if result.audio_codec and result.audio_codec != self.config.audio_codec:
            self.config.audio_codec = result.audio_codec
            changed = True
        if result.adjustments:
            changed = True
            if notify:
                self.show_message(result.warning or result.reason)
        if changed:
            self._save_config()
        return True

    def set_video_codec(self, codec: str) -> None:
        if self._reject_setting_during_recording(_('видеокодек')):
            return
        if codec not in ("auto", "h264", "hevc", "vp9", "av1"):
            return
        label = compatibility.VIDEO_LABELS.get(codec, codec)
        if codec == "auto":
            containers = self._available_containers_for("auto")
            if not containers:
                result = compatibility.check_compatibility(
                    self.config.container, "auto", profile=self._compat_profile(), encoder="auto"
                )
                self.show_message(
                    result.reason or _('Нет доступного видеокодека GStreamer'), error=True
                )
                self._refresh_settings()
                return
            if self.config.container not in containers:
                if len(containers) == 1:
                    self.config.container = containers[0]
                else:
                    self.show_message(
                        _('Выберите совместимый контейнер для автоматического кодека: ')
                        + ", ".join(encoders.container_spec(key).title for key in containers),
                        error=True,
                    )
                    self._refresh_settings()
                    return
            self.config.video_codec = "auto"
        else:
            containers = self._available_containers_for(codec)
            if not containers:
                result = compatibility.check_compatibility(
                    self.config.container, codec, profile=self._compat_profile(), encoder="auto"
                )
                self.show_message(
                    result.reason or _('Видеокодек {} недоступен в GStreamer').format(label), error=True
                )
                self._refresh_settings()
                return
            if self.config.container not in containers:
                if len(containers) == 1:
                    previous = self.config.container
                    self.config.container = containers[0]
                    self.config.video_codec = codec
                    self.show_message(
                        _('Контейнер {} несовместим с {}; выбран {}').format(encoders.container_spec(previous).title, label, encoders.container_spec(containers[0]).title)
                    )
                else:
                    options = ", ".join(encoders.container_spec(key).title for key in containers)
                    self.show_message(
                        _('Видеокодек {} несовместим с контейнером {}. Доступные контейнеры: {}').format(label, encoders.container_spec(self.config.container).title, options),
                        error=True,
                    )
                    self._refresh_settings()
                    return
            else:
                self.config.video_codec = codec
            if self.config.encoder != "auto" and self.config.encoder not in compatibility.video_encoders_for(
                self.config.container, codec
            ):
                self.config.encoder = "auto"
                self.show_message(
                    _('Кодировщик несовместим с {}; выбран автоматический выбор').format(label), error=True
                )
        if not self._adjust_audio_codec(notify=False):
            self._refresh_settings()
            return
        self._save_config()
        self._refresh_settings()

    def set_container(self, container: str) -> None:
        if self._reject_setting_during_recording(_('контейнер')):
            return
        if container not in encoders.CONTAINERS:
            return
        containers = self._available_containers_for(self.config.video_codec)
        if container not in containers:
            result = compatibility.check_compatibility(
                container,
                self.config.video_codec,
                profile=self._compat_profile(),
                encoder="auto",
            )
            self.show_message(
                result.reason
                or _('Контейнер {} несовместим с выбранным кодеком').format(encoders.container_spec(container).title),
                error=True,
            )
            self._refresh_settings()
            return
        if not compatibility.available_audio_codecs(container):
            self.show_message(
                _('Нет доступного аудиокодека для контейнера {}').format(encoders.container_spec(container).title),
                error=True,
            )
            self._refresh_settings()
            return
        self.config.container = container
        if self.config.encoder != "auto":
            result = compatibility.check_compatibility(
                container,
                self.config.video_codec,
                profile=self._compat_profile(),
                encoder=self.config.encoder,
            )
            if not result.ok:
                self.config.encoder = "auto"
                self.show_message(
                    _('Выбранный кодировщик несовместим с новым контейнером; выбран автоматический выбор'),
                    error=True,
                )
        self._adjust_audio_codec(notify=True)
        self._save_config()
        self._refresh_settings()

    def set_audio_codec(self, codec: str) -> None:
        if self._reject_setting_during_recording(_('аудиокодек')):
            return
        if codec not in ("aac", "opus"):
            return
        result = compatibility.resolve_audio(self.config.container, codec)
        if not result.ok or not result.audio_codec:
            self.show_message(result.reason or _('Аудиокодек недоступен'), error=True)
            self._refresh_settings()
            return
        self.config.audio_codec = result.audio_codec
        if result.adjusted:
            self.show_message(result.warning or result.reason)
        self._save_config()
        self._refresh_settings()

    def set_audio_bitrate_kbps(self, value: int) -> None:
        if self._reject_setting_during_recording(_('аудиобитрейт')):
            return
        self.config.audio_bitrate_kbps = max(32, min(512, int(value)))
        self._save_config()
        self._refresh_settings()

    def set_encoder(self, factory: str) -> None:
        if self._reject_setting_during_recording(_('кодировщик')):
            return
        result = compatibility.check_compatibility(
            self.config.container,
            self.config.video_codec,
            profile=self._compat_profile(),
            encoder=factory,
        )
        if factory != "auto" and not result.ok:
            self.show_message(result.reason or _('Кодировщик несовместим с выбранной комбинацией'), error=True)
            self._refresh_settings()
            return
        self.config.encoder = factory
        self._save_config()
        self._refresh_settings()

    def set_language_setting(self, value: str) -> None:
        key = normalize_language(value)
        self.config.language = key
        set_language(key)
        self._save_config()

    def set_theme_setting(self, value: str) -> None:
        key = normalize_theme(value)
        self.config.theme = key
        self._save_config()
        pilot.apply_theme(self, key)
        if self.settings_window is not None:
            pilot.apply_theme(self.settings_window, key)
            dialog = getattr(self.settings_window, "_custom_dialog", None)
            if dialog is not None:
                pilot.apply_theme(dialog, key)
            self.settings_window.refresh()

    def _retranslate_ui(self) -> None:
        if self._closing:
            return
        self.set_title(APP_NAME)
        self.settings_button.set_tooltip_text(_('Настройки'))
        self.folder_button.set_tooltip_text(_('Открыть папку сохранения видео'))
        self.single_mode_button.set_tooltip_text(_('Одна камера'))
        self.dual_mode_button.set_tooltip_text(_('Режим двух камер'))
        self.screencast_button.set_tooltip_text(_('Скринкаст'))
        self.swap_cameras_button.set_tooltip_text(_('Сменить камеры'))
        self.minimal_button.set_tooltip_text(_('Минимальный режим'))
        if self.camera is not None:
            self.camera_dropdown.set_tooltip_text(
                _('Выбор камеры: {}').format(self.camera.label)
            )
        else:
            self.camera_dropdown.set_tooltip_text(_('Выбор камеры'))
        if not self.cameras:
            self.camera_dropdown.set_model(Gtk.StringList.new([_('Поиск камер…')]))
        else:
            for item in self.cameras:
                if getattr(item, "is_screen", False):
                    item.name = _('Трансляция экрана')
            self._rebuild_camera_dropdown(self.cameras, self.camera)
        if self._recording:
            self.record_button.add_css_class("recording")
            self.record_button.set_label("■")
            self.record_button.set_tooltip_text(_('Остановить запись'))
        else:
            self.record_button.remove_css_class("recording")
            self.record_button.set_label("●")
            self.record_button.set_tooltip_text(_('Начать запись'))
        self.minimal_panel.retranslate()
        if self.audio_devices:
            from dataclasses import replace

            self.audio_devices = [
                replace(device, name=render_message(device.name))
                for device in self.audio_devices
            ]
        self._render_status_message()
        self._render_save_notification()
        self._update_audio_indicator()
        self._update_info_label()
        if self.settings_window is not None:
            self.settings_window.refresh()

    def set_audio_enabled(self, enabled: bool) -> None:
        if self._reject_setting_during_recording(_('запись звука')):
            self._refresh_settings()
            return
        self.config.audio_enabled = enabled
        self._save_config()
        self._refresh_audio_monitor()

    def set_audio_device(self, device_id: str | None) -> None:
        if self._reject_setting_during_recording(_('микрофон')):
            self._refresh_settings()
            return
        self.config.audio_device = device_id
        self._save_config()
        self._refresh_audio_monitor()

    def set_mic_gain(self, value: int) -> None:
        self.config.mic_gain = max(0, min(200, value))
        self._save_config()
        self._refresh_audio_monitor()

    def set_blur_enabled(self, enabled: bool) -> bool:
        target = self._effects_camera()
        if enabled:
            available, message = blur_available()
            self._blur_cache = (available, message)
            if not available:
                self.show_message(_('Размытие недоступно: {}').format(message), error=True)
                return False
        else:
            self._blur_cache = None
        self._blur_error_reported = False
        self._materialize_primary_effects()
        if target is not None:
            self._ensure_effects(target.id).blur_enabled = enabled
        else:
            self.config.blur_enabled = enabled
        self._save_config()
        active_ids = set()
        if self.camera is not None:
            active_ids.add(self.camera.id)
        front = getattr(self.preview, "front_camera", None) if self.preview is not None else None
        if front is not None:
            active_ids.add(front.id)
        if target is not None and target.id in active_ids and self.camera is not None:
            self._restart_preview()
        elif self.camera is not None and target is None:
            self._restart_preview()
        return True

    def _update_effects_field(self, field: str, value) -> None:
        target = self._effects_camera()
        self._materialize_primary_effects()
        if target is not None:
            setattr(self._ensure_effects(target.id), field, value)
        else:
            setattr(self.config, field, value)
        self._save_config()
        self._apply_blur_settings()

    def set_blur_strength(self, value: int) -> None:
        self._update_effects_field("blur_strength", max(0, min(100, int(value))))

    def set_blur_quality(self, quality: str) -> None:
        if quality not in ("high", "balanced", "performance"):
            return
        self._update_effects_field("blur_quality", quality)

    def set_blur_softness(self, value: int) -> None:
        self._update_effects_field("blur_softness", max(0, min(100, int(value))))

    def _apply_blur_settings(self) -> None:
        target = self._effects_camera()
        if self.preview is None or target is None:
            return
        effects = self._effects_for(target.id)
        settings = BlurSettings(
            effects.blur_strength, effects.blur_quality, effects.blur_softness
        )
        primary_worker = getattr(self.preview, "worker", None)
        if (
            primary_worker is not None
            and self.camera is not None
            and target.id == self.camera.id
        ):
            primary_worker.update_settings(settings)
        front = getattr(self.preview, "front_camera", None)
        if (
            front is not None
            and target.id == front.id
            and getattr(self.preview, "front_worker", None) is not None
        ):
            self.preview.front_worker.update_settings(settings)

    def set_output_dir(self, path: str) -> None:
        self.config.output_dir = path
        self._save_config()

    def _apply_screencast_output_plan(self, camera, plan: ModePlan) -> ModePlan:
        if not self._is_screen_camera(camera):
            return plan
        width = self.config.screencast_output_width
        height = self.config.screencast_output_height
        fps = self.config.screencast_output_fps
        if width and height:
            target_fps = int(fps) if fps else int(plan.target_fps)
            return ModePlan(
                int(width),
                int(height),
                target_fps,
                target_fps,
                False,
                "YUYV",
            )
        if fps:
            target_fps = int(fps)
            return ModePlan(
                plan.width,
                plan.height,
                target_fps,
                target_fps,
                plan.mjpeg,
                plan.format,
            )
        return plan

    def set_screencast_output_resolution(
        self, width: int | None, height: int | None, fps: int | None
    ) -> bool:
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._refresh_settings()
            return False
        if width is None or height is None:
            self.config.screencast_output_width = None
            self.config.screencast_output_height = None
        else:
            self.config.screencast_output_width = int(width)
            self.config.screencast_output_height = int(height)
        self.config.screencast_output_fps = int(fps) if fps else None
        self.config.normalize()
        self._save_config()
        if self._is_screen_camera(self.camera):
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_screencast_camera_enabled(self, enabled: bool) -> bool:
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._refresh_settings()
            return False
        self.config.screencast_camera_enabled = bool(enabled)
        if enabled:
            webcam = self._camera_by_id(self.config.dual_front_camera)
            if webcam is None or self._is_screen_camera(webcam):
                webcam = self._preferred_webcam()
            if webcam is not None:
                self.config.dual_front_camera = webcam.id
        self._save_config()
        if self._is_screencast_mode():
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_screencast_gif_export(self, enabled: bool, fps: int | None = None) -> bool:
        self.config.screencast_gif_export = bool(enabled)
        if fps is not None:
            self.config.screencast_gif_fps = int(fps)
        self.config.normalize()
        self._save_config()
        self._refresh_settings()
        return True

    def set_screencast_gif_fps(self, fps: int) -> bool:
        self.config.screencast_gif_fps = int(fps)
        self.config.normalize()
        self._save_config()
        self._refresh_settings()
        return True

    def set_screencast_countdown_seconds(self, seconds: int) -> bool:
        self.config.screencast_countdown_seconds = int(seconds)
        self.config.normalize()
        self._save_config()
        self._refresh_settings()
        return True

    def set_mode_quality(
        self, mode_key: str, kind: str | None = None, bitrate: int | None = None
    ) -> bool:
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._refresh_settings()
            return False
        current = self.config.mode_profiles.get(mode_key)
        if current is None:
            current = StoredProfile(
                kind=self.config.profile,
                width=self.config.width,
                height=self.config.height,
                fps=self.config.fps,
                mjpeg=self.config.format == "MJPG",
                bitrate_kbps=self.config.bitrate_kbps,
                format=self.config.format,
                manual=False,
            )
        new_kind = normalize_profile(kind if kind is not None else current.kind)
        new_bitrate = int(bitrate) if bitrate is not None else int(current.bitrate_kbps)
        camera = None
        regular = self._regular_cameras()
        if mode_key == "screencast":
            camera = self._screen_camera()
        elif mode_key == "dual":
            primary = self._camera_by_id(self.config.dual_primary_camera)
            camera = primary if primary is not None and not self._is_screen_camera(primary) else None
            if camera is None:
                camera = next((item for item in regular if item.id != self.config.dual_front_camera), None)
            if camera is None and regular:
                camera = regular[0]
        else:
            camera = self.camera if self.camera is not None and not self._is_screen_camera(self.camera) else None
            if camera is None and regular:
                camera = regular[0]
        plan = None
        if camera is not None and getattr(camera, "modes", ()):
            try:
                plan, _ = build_plan(new_kind, camera.modes)
            except Exception:  # noqa: BLE001
                plan = None
        bitrate_value = max(100, min(20000, new_bitrate))
        self.config.mode_profiles[mode_key] = StoredProfile(
            kind=new_kind,
            width=plan.width if plan is not None else current.width,
            height=plan.height if plan is not None else current.height,
            fps=plan.target_fps if plan is not None else current.fps,
            mjpeg=plan.mjpeg if plan is not None else current.mjpeg,
            bitrate_kbps=bitrate_value,
            format=plan.format if plan is not None else current.format,
            manual=False,
        )
        self._save_config()
        if self._current_mode_key() == mode_key:
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_screencast_camera_resolution(
        self, width: int | None, height: int | None, fps: int | None
    ) -> bool:
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._refresh_settings()
            return False
        if width is None or height is None:
            self.config.screencast_camera_width = None
            self.config.screencast_camera_height = None
        else:
            self.config.screencast_camera_width = int(width)
            self.config.screencast_camera_height = int(height)
        self.config.screencast_camera_fps = int(fps) if fps else None
        self.config.normalize()
        self._save_config()
        if self.config.dual_camera_enabled and self._is_screen_camera(self.camera):
            self._restart_preview()
        self._refresh_settings()
        return True

    def blur_status(self, force: bool = False) -> tuple[bool, str]:
        if force or self._blur_cache is None:
            self._blur_cache = blur_available()
        return self._blur_cache

    def note_blur_runtime_error(self, message: str) -> None:
        if self._blur_error_reported:
            return
        self._blur_error_reported = True
        self._blur_cache = (False, _('обработка размытия остановлена: {}').format(message))
        log.error("размытие остановлено: %s", message)
        self.show_message(_('Размытие остановлено: {}').format(message), error=True)
        self._refresh_settings()

    def _restart_preview(self) -> None:
        if self.camera is None or self.recording or self.recorder is not None:
            return
        self._start_camera(self.camera)

    # ------------------------------------------------------------ dual camera
    def _camera_by_id(self, camera_id: str | None) -> CameraDevice | None:
        if not camera_id:
            return None
        return next(
            (item for item in self.cameras if item.id == camera_id or item.matches(camera_id)),
            None,
        )

    @property
    def dual_camera_available(self) -> bool:
        return len(self.cameras) >= 2

    def dual_cameras(self) -> tuple[CameraDevice, CameraDevice] | None:
        """Возвращает (основная, фронтальная) из обнаруженных камер или None."""
        if len(self.cameras) < 2:
            return None
        primary = self._camera_by_id(self.config.dual_primary_camera)
        if primary is None and self.camera is not None:
            primary = next((item for item in self.cameras if item.id == self.camera.id), None)
        if primary is None:
            primary = self.cameras[0]
        if self._is_screen_camera(primary) and not bool(
            getattr(self.config, "screencast_camera_enabled", True)
        ):
            return None
        front = self._camera_by_id(self.config.dual_front_camera)
        if front is not None and (front.id == primary.id or front.path == primary.path):
            front = None
        if front is None:
            front = next(
                (
                    item
                    for item in self.cameras
                    if item.id != primary.id and item.path != primary.path
                ),
                None,
            )
        if front is None:
            return None
        return primary, front

    def dual_active_pair(self) -> tuple[CameraDevice, CameraDevice] | None:
        if not self.config.dual_camera_enabled:
            return None
        return self.dual_cameras()

    def _dual_preview_key(self):
        pair = self.dual_active_pair()
        if pair is None:
            return None
        primary, front = pair
        return (
            primary.id,
            primary.path,
            front.id,
            front.path,
            normalize_mask(self.config.front_mask),
            normalize_mask_position(self.config.front_mask_position),
            normalize_mask_size(self.config.front_mask_size),
        )

    def _dual_edit_allowed(self) -> bool:
        if self._recording or self.recorder is not None or self._busy_purpose == "recording":
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._refresh_settings()
            return False
        if self._busy and self._busy_purpose != "preview":
            self.show_message(_('Дождитесь завершения переключения камеры.'), error=True)
            self._refresh_settings()
            return False
        return True

    def _is_screen_camera(self, camera) -> bool:
        return bool(
            camera is not None
            and (getattr(camera, "is_screen", False) or camera.id == SCREEN_SOURCE_ID)
        )

    def _screen_camera(self):
        return next(
            (item for item in self.cameras if self._is_screen_camera(item)),
            None,
        )

    def _regular_cameras(self):
        return [
            item
            for item in self.cameras
            if not self._is_screen_camera(item) and getattr(item, "modes", ())
        ]

    def _screencast_primary_camera(self):
        if not self.config.dual_camera_enabled:
            return None
        primary = self._camera_by_id(self.config.dual_primary_camera)
        if primary is None and self.camera is not None and self._is_screen_camera(self.camera):
            primary = self.camera
        return primary if self._is_screen_camera(primary) else None

    def _is_screencast_mode(self) -> bool:
        return self._screencast_primary_camera() is not None

    def _is_dual_camera_mode(self) -> bool:
        pair = self.dual_active_pair()
        if pair is None:
            return False
        primary, front = pair
        return not self._is_screen_camera(primary) and not self._is_screen_camera(front)

    def _update_mode_buttons(self) -> None:
        if not hasattr(self, "screencast_button"):
            return
        self._updating_mode = True
        try:
            self.single_mode_button.set_active(not self.config.dual_camera_enabled)
            self.screencast_button.set_active(self._is_screencast_mode())
            self.dual_mode_button.set_active(self._is_dual_camera_mode())
        finally:
            self._updating_mode = False
        blocked = bool(
            self._recording
            or self.recorder is not None
            or (self._busy and self._busy_purpose == "recording")
            or self._countdown_remaining > 0
        )
        regular = self._regular_cameras()
        screen = self._screen_camera()
        self.single_mode_button.set_sensitive(not blocked and bool(self.cameras))
        self.screencast_button.set_sensitive(
            not blocked and screen is not None
        )
        self.dual_mode_button.set_sensitive(
            not blocked and len(regular) >= 2
        )
        dual_active = self._is_dual_camera_mode()
        if hasattr(self, "swap_cameras_button"):
            self.swap_cameras_button.set_visible(dual_active)
            self.swap_cameras_button.set_sensitive(
                not blocked and dual_active and self.dual_active_pair() is not None
            )

    def swap_dual_cameras(self) -> bool:
        if not self._is_dual_camera_mode():
            self._update_mode_buttons()
            return False
        if not self._dual_edit_allowed():
            return False
        pair = self.dual_active_pair()
        if pair is None:
            self._update_mode_buttons()
            return False
        primary, front = pair
        self.config.dual_primary_camera = front.id
        self.config.dual_front_camera = primary.id
        self.config.camera = front.id
        self._save_config()
        self._update_mode_buttons()
        if self.camera is None or self.camera.id != front.id or self.preview is None:
            self._start_camera(front)
        else:
            self._restart_preview()
        self._sync_camera_dropdown_selection()
        self.show_message(
            _('Камеры поменяны местами: {} ↔ {}').format(front.name, primary.name)
        )
        return True

    def _on_single_mode_toggled(self, button: Gtk.ToggleButton) -> None:
        if self._updating_mode:
            return
        if button.get_active():
            self.set_single_camera_mode()
        else:
            self._update_mode_buttons()

    def _on_screencast_toggled(self, button: Gtk.ToggleButton) -> None:
        if self._updating_mode:
            return
        self.set_screencast_mode(button.get_active())

    def _on_dual_mode_toggled(self, button: Gtk.ToggleButton) -> None:
        if self._updating_mode:
            return
        self.set_dual_camera_mode(button.get_active())

    def set_single_camera_mode(self) -> bool:
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._update_mode_buttons()
            return False
        if not self.config.dual_camera_enabled:
            self._update_mode_buttons()
            return True
        target = None
        if self.camera is not None and not self._is_screen_camera(self.camera):
            target = next(
                (item for item in self._regular_cameras() if item.id == self.camera.id),
                None,
            )
        if target is None:
            target = self._preferred_webcam()
        if target is None:
            target = self.camera or self._screen_camera()
        self.config.dual_camera_enabled = False
        if target is not None:
            self.config.camera = target.id
            self.config.dual_primary_camera = target.id
        self._save_config()
        self._update_mode_buttons()
        self._rebuild_camera_dropdown(self.cameras, target)
        if target is not None:
            if self.camera is not None and self.camera.id == target.id and self.preview is not None:
                self._restart_preview()
            else:
                self._start_camera(target)
        self._sync_camera_dropdown_selection()
        return True

    def _preferred_webcam(self):
        regular = self._regular_cameras()
        if not regular:
            return None
        if self.camera is not None:
            current = next((item for item in regular if item.id == self.camera.id), None)
            if current is not None:
                return current
        configured = self._camera_by_id(self.config.dual_front_camera)
        if configured is not None and configured in regular:
            return configured
        if self._last_non_screen_camera is not None:
            last = next(
                (item for item in regular if item.id == self._last_non_screen_camera.id),
                None,
            )
            if last is not None:
                return last
        return regular[0]

    def set_screencast_mode(self, enabled: bool) -> bool:
        enabled = bool(enabled)
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._update_mode_buttons()
            return False
        if not enabled:
            if not self._is_screencast_mode():
                self._update_mode_buttons()
                return True
            webcam = self._preferred_webcam()
            self.config.dual_camera_enabled = False
            if webcam is not None:
                self.config.dual_primary_camera = webcam.id
                self.config.camera = webcam.id
            self._save_config()
            self._update_mode_buttons()
            self._rebuild_camera_dropdown(self.cameras, webcam)
            if webcam is not None:
                if self.camera is not None and self.camera.id == webcam.id and self.preview is not None:
                    self._restart_preview()
                else:
                    self._start_camera(webcam)
            self._sync_camera_dropdown_selection()
            return True
        screen = self._screen_camera()
        regular = self._regular_cameras()
        if screen is None:
            self.show_message(
                _('Режим скринкаста недоступен: нет источника трансляции экрана'),
                error=True,
            )
            self._update_mode_buttons()
            return False
        webcam = (
            self._preferred_webcam()
            if bool(getattr(self.config, "screencast_camera_enabled", True))
            else None
        )
        self.config.dual_camera_enabled = True
        self.config.dual_primary_camera = screen.id
        if webcam is not None:
            self.config.dual_front_camera = webcam.id
        self.config.camera = screen.id
        self._save_config()
        self._update_mode_buttons()
        self._rebuild_camera_dropdown(self.cameras, screen)
        if self.camera is None or self.camera.id != screen.id or self.preview is None:
            self._start_camera(screen)
        else:
            self._restart_preview()
        self._sync_camera_dropdown_selection()
        return True

    def set_dual_camera_mode(self, enabled: bool) -> bool:
        enabled = bool(enabled)
        if self._recording or self.recorder is not None or (
            self._busy and self._busy_purpose != "preview"
        ):
            self.show_message(
                _('Во время записи параметры двух камер изменить нельзя — остановите запись.'),
                error=True,
            )
            self._update_mode_buttons()
            return False
        if not enabled:
            if not self._is_dual_camera_mode():
                self._update_mode_buttons()
                return True
            return self.set_dual_camera_enabled(False)
        regular = self._regular_cameras()
        if len(regular) < 2:
            self.show_message(
                _('Для записи с двух камер подключите вторую камеру.'),
                error=True,
            )
            self._update_mode_buttons()
            return False
        primary = None
        if self.camera is not None:
            primary = next((item for item in regular if item.id == self.camera.id), None)
        if primary is None:
            configured = self._camera_by_id(self.config.dual_primary_camera)
            if configured is not None and configured in regular:
                primary = configured
        if primary is None:
            primary = regular[0]
        front = None
        configured_front = self._camera_by_id(self.config.dual_front_camera)
        if (
            configured_front is not None
            and configured_front in regular
            and configured_front.id != primary.id
            and configured_front.path != primary.path
        ):
            front = configured_front
        if front is None:
            front = next(
                (
                    item
                    for item in regular
                    if item.id != primary.id and item.path != primary.path
                ),
                None,
            )
        if front is None:
            self._update_mode_buttons()
            return False
        self.config.dual_camera_enabled = True
        self.config.dual_primary_camera = primary.id
        self.config.dual_front_camera = front.id
        self.config.camera = primary.id
        self._save_config()
        self._update_mode_buttons()
        self._rebuild_camera_dropdown(self.cameras, primary)
        if self.camera is None or self.camera.id != primary.id or self.preview is None:
            self._start_camera(primary)
        else:
            self._restart_preview()
        self._sync_camera_dropdown_selection()
        return True

    def set_dual_camera_enabled(self, enabled: bool) -> bool:
        enabled = bool(enabled)
        if enabled and self.dual_cameras() is None:
            self.show_message(_('Для записи с двух камер подключите две камеры.'), error=True)
            self._refresh_settings()
            return False
        if not self._dual_edit_allowed():
            return False
        if enabled:
            pair = self.dual_cameras()
            if pair is None:
                self._refresh_settings()
                return False
            primary, front = pair
            self.config.dual_camera_enabled = True
            self.config.dual_primary_camera = primary.id
            self.config.dual_front_camera = front.id
            self.config.front_mask = normalize_mask(self.config.front_mask)
            self._save_config()
            if self.camera is None or self.camera.id != primary.id or self.preview is None:
                self._start_camera(primary)
            else:
                self._restart_preview()
            self.show_message(
                _('Режим двух камер включён: {} + {}').format(primary.name, front.name)
            )
            return True
        self.config.dual_camera_enabled = False
        self._save_config()
        target = self.camera
        if target is None:
            pair = self.dual_cameras()
            target = pair[0] if pair is not None else None
        if target is not None:
            if self.preview is None or self.camera is None or self.camera.id != target.id:
                self._start_camera(target)
            else:
                self._restart_preview()
        self._refresh_settings()
        return True

    def set_dual_primary_camera(self, camera_id: str) -> bool:
        camera = self._camera_by_id(camera_id)
        if camera is None:
            self._refresh_settings()
            return False
        pair = self.dual_cameras()
        front = None
        if pair is not None:
            if pair[0].id == camera.id:
                front = pair[1]
            elif pair[1].id != camera.id and pair[1].path != camera.path:
                front = pair[1]
        if front is None:
            front = next(
                (
                    item
                    for item in self.cameras
                    if item.id != camera.id and item.path != camera.path
                ),
                None,
            )
        if self.config.dual_camera_enabled:
            if front is None:
                self.show_message(_('Для двух камер нужны два разных устройства.'), error=True)
                self._refresh_settings()
                return False
            if not self._dual_edit_allowed():
                return False
        self.config.dual_primary_camera = camera.id
        if front is not None and (
            self.config.dual_front_camera in (None, camera.id)
            or self.config.dual_front_camera == camera.path
        ):
            self.config.dual_front_camera = front.id
        elif self.config.dual_front_camera in (None, camera.id, camera.path):
            self.config.dual_front_camera = front.id if front is not None else None
        self._save_config()
        if self.config.dual_camera_enabled:
            if self.camera is None or self.camera.id != camera.id or self.preview is None:
                self._start_camera(camera)
            else:
                self._restart_preview()
        elif self.camera is not None and self.camera.id != camera.id:
            self.switch_camera(camera)
        self._refresh_settings()
        return True

    def set_dual_front_camera(self, camera_id: str) -> bool:
        front = self._camera_by_id(camera_id)
        if front is None:
            self._refresh_settings()
            return False
        pair = self.dual_cameras()
        primary = pair[0] if pair is not None else self.camera
        if primary is not None and (front.id == primary.id or front.path == primary.path):
            self.show_message(
                _('Основная и фронтальная камеры должны быть разными устройствами.'),
                error=True,
            )
            self._refresh_settings()
            return False
        if self.config.dual_camera_enabled and not self._dual_edit_allowed():
            return False
        self.config.dual_front_camera = front.id
        self._save_config()
        if self.config.dual_camera_enabled:
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_front_mask(self, mask_id: str) -> bool:
        mask = normalize_mask(mask_id)
        if self.config.dual_camera_enabled and not self._dual_edit_allowed():
            return False
        if self.config.front_mask == mask:
            self._refresh_settings()
            return True
        self.config.front_mask = mask
        self._save_config()
        if self.config.dual_camera_enabled:
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_front_mask_position(self, position: str) -> bool:
        place = normalize_mask_position(position)
        if self.config.dual_camera_enabled and not self._dual_edit_allowed():
            return False
        if self.config.front_mask_position == place:
            self._refresh_settings()
            return True
        self.config.front_mask_position = place
        self._save_config()
        if self.config.dual_camera_enabled:
            self._restart_preview()
        self._refresh_settings()
        return True

    def set_front_mask_size(self, size: int | float) -> bool:
        percent = normalize_mask_size(size)
        if self.config.dual_camera_enabled and not self._dual_edit_allowed():
            return False
        if self.config.front_mask_size == percent:
            self._refresh_settings()
            return True
        self.config.front_mask_size = percent
        self._save_config()
        if self.config.dual_camera_enabled:
            self._restart_preview()
        self._refresh_settings()
        return True

    # ------------------------------------------------------- minimal geometry
    def _screen_size(self) -> tuple[int, int]:
        try:
            display = self.get_display() or Gdk.Display.get_default()
            if display is not None:
                monitor = None
                surface = self.get_surface()
                if surface is not None:
                    try:
                        monitor = display.get_monitor_at_surface(surface)
                    except Exception:  # noqa: BLE001
                        monitor = None
                if monitor is None:
                    monitors = display.get_monitors()
                    if monitors is not None and monitors.get_n_items() > 0:
                        monitor = monitors.get_item(0)
                if monitor is not None:
                    geometry = monitor.get_geometry()
                    if geometry.width > 0 and geometry.height > 0:
                        return int(geometry.width), int(geometry.height)
        except Exception:  # noqa: BLE001
            log.debug("не удалось определить размер экрана", exc_info=True)
        return 1920, 1080

    def _preview_aspect_ratio(self) -> float:
        preview = self.preview
        actual = getattr(preview, "actual_mode", None) if preview is not None else None
        if actual is not None:
            width = int(getattr(actual, "width", 0) or 0)
            height = int(getattr(actual, "height", 0) or 0)
            if width > 0 and height > 0:
                return width / height
        plan = self.plan
        if plan is not None and plan.width > 0 and plan.height > 0:
            return plan.width / plan.height
        return 16 / 9

    def minimal_window_target(self):
        width, height = self._screen_size()
        target = minimal_window_size(self.config.minimal_window_percent, width, height)
        aspect = self._preview_aspect_ratio()
        if aspect <= 0:
            return target
        if target.width / target.height > aspect:
            fit_width = max(1, round(target.height * aspect))
            fit_height = target.height
        else:
            fit_width = target.width
            fit_height = max(1, round(target.width / aspect))
        return WindowSize(
            fit_width,
            fit_height,
            aspect,
            adaptive_state(fit_width, fit_height),
        )

    def set_minimal_window_percent(self, value: int) -> bool:
        try:
            percent = int(round(float(value)))
        except (TypeError, ValueError):
            return False
        percent = max(MIN_MINIMAL_WINDOW_PERCENT, min(MAX_MINIMAL_WINDOW_PERCENT, percent))
        self.config.minimal_window_percent = percent
        self._save_config()
        if self._minimal:
            self._resize_to_minimal()
        self._refresh_settings()
        return True

    def _resize_to_minimal(self) -> None:
        target = self.minimal_window_target()
        self.set_default_size(target.width, target.height)
        self._apply_adaptive_state(target.width, target.height)
        self.queue_resize()

    def _remember_window_size(self) -> None:
        if self._minimal:
            if self._normal_window_size is not None:
                self.config.window_width, self.config.window_height = self._normal_window_size
            return
        if self.get_width() > 0 and self.get_height() > 0:
            self.config.window_width = self.get_width()
            self.config.window_height = self.get_height()

    # ------------------------------------------------------------- minimal UI
    def set_minimal(self, enabled: bool) -> None:
        enabled = bool(enabled)
        was_minimal = self._minimal
        if enabled and not was_minimal:
            width, height = self.get_width(), self.get_height()
            if width > 0 and height > 0:
                self._normal_window_size = (width, height)
            else:
                self._normal_window_size = (
                    max(200, self.config.window_width),
                    max(150, self.config.window_height),
                )
        self._minimal = enabled
        self.header.set_visible(not enabled)
        self.bottom_bar.set_visible(not enabled)
        self.minimal_panel.set_visible(enabled)
        self.picture.set_content_fit(
            Gtk.ContentFit.COVER if enabled else Gtk.ContentFit.CONTAIN
        )
        if enabled:
            self.add_css_class("minimal-mode")
        else:
            self.remove_css_class("minimal-mode")
        self.config.minimal_mode = enabled
        if enabled:
            self.minimal_panel.set_recording(self._recording, self.recorder.elapsed if self.recorder else 0)
            self._resize_to_minimal()
            self.minimal_panel.grab_focus()
        else:
            self.record_button.grab_focus()
            if was_minimal:
                if self._normal_window_size is not None:
                    width, height = self._normal_window_size
                else:
                    width, height = self.config.window_width, self.config.window_height
                width, height = max(200, int(width)), max(150, int(height))
                self.set_default_size(width, height)
                self._apply_adaptive_state(width, height)
                self.queue_resize()
            else:
                self._apply_adaptive_state(self.get_width(), self.get_height())
        self._save_config()

    def _is_interactive_widget(self, widget) -> bool:
        interactive_types = (
            Gtk.Button,
            Gtk.Range,
            Gtk.Switch,
            Gtk.DropDown,
            Gtk.Entry,
            Gtk.SpinButton,
            Gtk.Text,
            Gtk.LinkButton,
            Gtk.CheckButton,
        )
        while widget is not None and widget is not self:
            if widget is self.minimal_panel:
                return True
            if isinstance(widget, interactive_types):
                return True
            classes = widget.get_css_classes()
            if "interactive" in classes or "slider" in classes:
                return True
            widget = widget.get_parent()
        return False

    def _can_start_minimal_move(self, x: float, y: float) -> bool:
        if not self._minimal:
            return False
        if is_edge_position(x, y, self.get_width(), self.get_height(), EDGE_DRAG_MARGIN):
            return False
        try:
            picked = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        except Exception:  # noqa: BLE001 - pick недоступен до отрисовки
            picked = None
        return not self._is_interactive_widget(picked)

    def _on_move_pressed(self, gesture, _n_press: int, x: float, y: float) -> None:
        if not self._can_start_minimal_move(x, y):
            return
        surface = self.get_surface()
        device = gesture.get_current_event_device()
        timestamp = gesture.get_current_event_time()
        if not isinstance(surface, Gdk.Toplevel) or device is None:
            return
        try:
            surface.begin_move(device, 1, x, y, timestamp)
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        except Exception as error:  # noqa: BLE001 - WM может не поддержать
            log.debug("перемещение окна недоступно: %s", error)

    def minimal_panel_geometry(self) -> tuple[int, int, int, int, int, int]:
        """Возвращает аллокации окна и панели для GUI-проверки."""
        window = self.get_allocation()
        panel = self.minimal_panel.get_allocation()
        return (window.x, window.y, window.width, window.height, panel.x, panel.width)

    def _on_key(self, _controller, keyval, _keycode, _state) -> bool:
        if keyval == Gdk.KEY_F11:
            self.set_minimal(not self._minimal)
            return True
        if keyval == Gdk.KEY_Escape and self._minimal:
            self.set_minimal(False)
            return True
        if keyval == Gdk.KEY_space:
            if _state & _SPACE_MODIFIERS:
                return False
            if self._space_pressed:
                return True
            self._space_pressed = True
            focus = self.get_focus()
            if focus is not None and self._is_interactive_widget(focus):
                return False
            self.toggle_recording()
            return True
        return False

    def _on_key_released(self, _controller, keyval, _keycode, _state) -> None:
        if keyval == Gdk.KEY_space:
            self._space_pressed = False

    def _on_active_changed(self, *_args) -> None:
        if not self.is_active():
            self._space_pressed = False

    def _check_size(self) -> bool:
        self._apply_adaptive_state(self.get_width(), self.get_height())
        return True

    def set_adaptive_state_for_test(self, width: int, height: int | None = None) -> str:
        """Публичная точка для GUI-проверки порогов без изменения окна."""
        self._apply_adaptive_state(width, height)
        return self._adaptive_state

    def _apply_adaptive_state(self, width: int, height: int | None = None) -> None:
        if width is None or height is None:
            current_w, current_h = self.get_width(), self.get_height()
            width = current_w if width is None else width
            height = current_h if height is None else height
        if self._minimal:
            state = adaptive_state(width, height)
            scale = ui_scale_for_window(width, height)
        else:
            state = "large"
            scale = 1.0
        set_ui_scale(scale)
        for name in ("large", "medium", "compact", "tiny"):
            if name == state:
                self.add_css_class(f"size-{name}")
            else:
                self.remove_css_class(f"size-{name}")
        self._adaptive_state = state
        spacing_base = {"large": 12, "medium": 8, "compact": 6, "tiny": 4}[state]
        spacing = max(2, round(spacing_base * scale))
        self.bottom_bar.set_spacing(spacing)
        self.bottom_bar.set_margin_bottom(
            max(3, round({"large": 18, "medium": 14, "compact": 10, "tiny": 8}[state] * scale))
        )
        self.mic_icon.set_pixel_size(max(12, round(20 * scale)))
        self.mic_icon.set_visible(True)
        title = self.header.get_title_widget()
        if title is not None:
            title.set_visible(state == "large")
        self.minimal_button.set_visible(state != "tiny")
        margin_base = {"large": 14, "medium": 10, "compact": 8, "tiny": 6}[state]
        margin = max(3, round(margin_base * scale))
        self.info_panel.set_margin_top(margin)
        self.info_panel.set_margin_start(margin)
        self.info_panel.set_margin_end(margin)
        self.status_label.set_margin_top(margin)
        self.status_label.set_margin_start(margin)
        self.status_label.set_margin_end(margin)
        self.recording_info_label.set_max_width_chars(
            {"large": 46, "medium": 40, "compact": 32, "tiny": 26}[state]
        )
        self.status_label.set_max_width_chars(
            {"large": 44, "medium": 38, "compact": 30, "tiny": 24}[state]
        )
        self.minimal_panel.set_adaptive(state, scale)
        pilot.apply_adaptive_state(self, state, scale)
        self._update_info_label()
        self._update_audio_indicator()

    # ----------------------------------------------------------------- status
    def show_message(self, text: str, error: bool = False) -> None:
        self._status_token += 1
        token = self._status_token
        self._status_message = text
        self.status_label.set_text(render_message(text))
        self.status_label.set_visible(True)
        if error:
            self.status_label.add_css_class("error")
        else:
            self.status_label.remove_css_class("error")
        if self._status_timeout_id:
            GLib.source_remove(self._status_timeout_id)
        self._status_timeout_id = GLib.timeout_add_seconds(9, self._hide_status, token)

    def _render_status_message(self) -> None:
        if self._status_message is not None:
            self.status_label.set_text(render_message(self._status_message))

    def _hide_status(self, token: int) -> bool:
        self._status_timeout_id = 0
        if token == self._status_token and not self._closing:
            self.status_label.set_visible(False)
            self._status_message = None
        return False

    def show_save_notification(self, path: str) -> None:
        """Всплывающее уведомление о сохранённом видео."""
        self._save_toast_token += 1
        token = self._save_toast_token
        self._save_toast_message = _('Файл сохранен {}').format(path)
        self._render_save_notification()
        self.save_notification.set_visible(True)
        if self._save_toast_timeout_id:
            GLib.source_remove(self._save_toast_timeout_id)
        self._save_toast_timeout_id = GLib.timeout_add_seconds(10, self._hide_save_notification, token)

    def _render_save_notification(self) -> None:
        if self._save_toast_message is not None:
            self.save_notification.set_text(render_message(self._save_toast_message))

    def _hide_save_notification(self, token: int) -> bool:
        self._save_toast_timeout_id = 0
        if token == self._save_toast_token and not self._closing:
            self.save_notification.set_visible(False)
            self._save_toast_message = None
        return False

    # ------------------------------------------------------------- monitoring
    def _setup_monitor(self) -> None:
        try:
            monitor = Gst.DeviceMonitor.new()
            monitor.add_filter("Video/Source", Gst.Caps.from_string("video/x-raw"))
            monitor.add_filter("Audio/Source", Gst.Caps.from_string("audio/x-raw"))
            monitor.start()
            self._monitor = monitor
            self._monitor_snapshot = self._monitor_devices()
            GLib.timeout_add_seconds(3, self._poll_monitor)
        except Exception as error:  # noqa: BLE001
            log.warning("монитор устройств недоступен: %s", error)
            self._monitor = None

    def _monitor_devices(self) -> tuple[frozenset[str], frozenset[str]]:
        video: set[str] = set()
        audio: set[str] = set()
        if self._monitor is None:
            return frozenset(), frozenset()
        try:
            for device in self._monitor.get_devices():
                properties = device.get_properties()
                display = device.get_display_name() or ""
                device_class = device.get_device_class() or ""
                if "Audio" in device_class:
                    components = ""
                    if properties is not None:
                        try:
                            components = str(properties.get_string("alsa.components") or "")
                        except Exception:  # noqa: BLE001
                            components = ""
                    audio.add(f"{display}|{components}")
                else:
                    path = None
                    if properties is not None:
                        try:
                            path = properties.get_string("api.v4l2.path")
                        except Exception:  # noqa: BLE001
                            path = None
                    video.add(path or display)
        except Exception as error:  # noqa: BLE001
            log.debug("не удалось прочитать устройства монитора: %s", error)
        return frozenset(video), frozenset(audio)

    def _poll_monitor(self) -> bool:
        if self._monitor is None:
            return False
        snapshot = self._monitor_devices()
        if snapshot != self._monitor_snapshot:
            old = self._monitor_snapshot
            self._monitor_snapshot = snapshot
            video_changed = snapshot[0] != old[0]
            audio_changed = snapshot[1] != old[1]
            log.info(
                "изменился состав устройств: камеры=%s, звук=%s",
                ", ".join(sorted(snapshot[0])) or "нет",
                ", ".join(sorted(snapshot[1])) or "нет",
            )
            if video_changed and not self._busy and not self._recording:
                self._discover_cameras_async()
            if audio_changed:
                self._discover_audio_async()
        return True

    # ------------------------------------------------------------------ close
    def _on_close(self, *_args) -> bool:
        if self._closing:
            return False
        self._closing = True
        self._remember_window_size()
        self._save_config()
        if self.recorder is not None:
            self._stop_recording(quit_after=True)
            return True
        self._shutdown()
        return False

    def _shutdown(self) -> None:
        for attribute in (
            "_timer_id",
            "_size_id",
            "_status_timeout_id",
            "_save_toast_timeout_id",
            "_countdown_source_id",
        ):
            timeout_id = getattr(self, attribute, 0)
            if timeout_id:
                GLib.source_remove(timeout_id)
                setattr(self, attribute, 0)
        self._countdown_remaining = 0
        if self._tray is not None:
            try:
                self._tray.close()
            except Exception:  # noqa: BLE001
                pass
            self._tray = None
        listener = getattr(self, "_language_listener", None)
        if listener is not None:
            unregister_listener(listener)
            self._language_listener = None
        self._stop_focus_worker()
        monitor = self._take_audio_monitor()
        if monitor is not None:
            try:
                monitor.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.settings_window is not None:
            self.settings_window.destroy()
            self.settings_window = None
        if self._monitor is not None:
            try:
                self._monitor.stop()
            except Exception:  # noqa: BLE001
                pass
            self._monitor = None
        cancel = self._preview_cancel
        if cancel is not None:
            cancel.set()
            self._preview_cancel = None
        self._stop_preview(wait=True)
        self._remember_window_size()
        self._save_config()
        application = self.get_application()
        if application is not None:
            application.quit()
