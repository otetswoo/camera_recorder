"""Окно настроек Camera Recorder."""

from __future__ import annotations
from ..i18n import (
    _,
    current_language,
    msgid_of,
    normalize_language,
    register_listener,
    set_language,
    unregister_listener,
)

import logging

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .. import APP_NAME, APP_ID, PROJECT_URL, __version__
from ..config import (
    Config,
    MAX_MINIMAL_WINDOW_PERCENT,
    MIN_MINIMAL_WINDOW_PERCENT,
    StoredFocus,
    normalize_theme,
)
from ..front_mask import (
    MAX_MASK_SIZE,
    MIN_MASK_SIZE,
    MASK_ORDER,
    MASK_POSITION_ORDER,
    mask_labels,
    mask_position_labels,
    normalize_mask,
    normalize_mask_position,
    normalize_mask_size,
)
from ..video import compatibility, encoders
from ..video.profiles import (
    PROFILE_ORDER,
    PROFILES,
    profile_description,
    profile_title,
    ModeSelectionError,
    available_formats,
    available_fps,
    available_resolutions,
    normalize_profile,
)
from . import pilot
from .geometry import minimal_window_size
from .widgets import dropdown, level_bar, section_header

log = logging.getLogger(__name__)


def _shorten_label(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


class SettingsWindow(Gtk.Window):
    def __init__(self, main_window) -> None:
        super().__init__(title=_('Настройки'), modal=True)
        self.main = main_window
        self.set_default_size(560, 760)
        self.set_transient_for(main_window)
        self._updating = False
        self._disposed = False
        self._audio_ids: list[str | None] = []
        self._encoder_factories: list[str] = []
        self._codec_keys = ["auto", "h264", "hevc", "vp9", "av1"]
        self._container_keys = ["mp4", "mkv", "webm"]
        self._audio_codec_keys = ["aac", "opus"]
        self._language_keys = ["auto", "ru", "en"]
        self._theme_keys = ["auto", "light", "dark"]
        self._static_labels: list[tuple[Gtk.Label, str]] = []
        self._section_labels: list[tuple[Gtk.Widget, str]] = []
        self._resolutions: list[tuple[int, int]] = []
        self._formats: list[str] = []
        self._rates: list[int] = []
        self._folder_dialog = None
        self._custom_dialog = None
        self._pending_profile_key: str | None = None
        self._profile_idle_id = 0
        self._pending_dual_action: tuple[str, str] | None = None
        self._dual_action_idle_id = 0
        self._pending_mask_size: int | None = None
        self._mask_size_timeout_id = 0
        self._dual_camera_ids: list[str] = []
        self._effects_camera_ids: list[str] = []
        self._screencast_camera_ids: list[str] = []
        self._screencast_camera_modes: list = []
        self._screencast_resolutions: list[tuple[int, int]] = []
        self._screencast_rates: list[int] = []

        # Окно использует системные декорации GNOME: собственные кнопки
        # закрытия и Gtk.HeaderBar не создаются, поэтому дублирования
        # элементов управления окном нет.
        self.connect("close-request", self._on_close_request)
        self.connect("destroy", self._on_destroy)

        scroller = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        self.scroller = scroller
        self.set_child(scroller)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.content_box = box
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)
        scroller.set_child(box)

        # --- язык интерфейса (первая настройка) ---------------------------
        self.language_dropdown = dropdown(
            [_('Автоматически'), _('Русский'), "English"]
        )
        self.language_dropdown.connect("notify::selected", self._on_language)
        box.append(self._row(_('Язык интерфейса'), self.language_dropdown))
        self.language_effective_label = Gtk.Label(xalign=0, wrap=True)
        self.language_effective_label.add_css_class("hint")
        box.append(self.language_effective_label)
        self.language_hint = Gtk.Label(
            label=_('Изменение языка применяется сразу.'),
            xalign=0,
            wrap=True,
        )
        self.language_hint.add_css_class("hint")
        box.append(self.language_hint)

        self.theme_dropdown = dropdown(
            [_('Автоматически'), _('Светлый'), _('Тёмный')]
        )
        self.theme_dropdown.connect("notify::selected", self._on_theme)
        box.append(self._row(_('Тема оформления'), self.theme_dropdown))
        self.theme_hint = Gtk.Label(
            label=_('Изменение темы применяется сразу.'),
            xalign=0,
            wrap=True,
        )
        self.theme_hint.add_css_class("hint")
        box.append(self.theme_hint)

        self.minimal_mode = Gtk.Switch()
        self.minimal_mode.connect("notify::active", self._on_minimal_mode)
        box.append(self._row(_('Минимальный режим'), self.minimal_mode))

        self.minimal_percent_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL,
            MIN_MINIMAL_WINDOW_PERCENT,
            MAX_MINIMAL_WINDOW_PERCENT,
            5,
        )
        self.minimal_percent_scale.set_draw_value(True)
        self.minimal_percent_scale.set_digits(0)
        self.minimal_percent_scale.set_value(40)
        self.minimal_percent_scale.connect("value-changed", self._on_minimal_percent)
        box.append(
            self._row(
                _('Размер окна, % от экрана'),
                self.minimal_percent_scale,
                expand=True,
            )
        )
        self.minimal_hint = Gtk.Label(xalign=0, wrap=True)
        self.minimal_hint.add_css_class("hint")
        box.append(self.minimal_hint)

        self.show_stream_info = Gtk.Switch()
        self.show_stream_info.set_tooltip_text(
            _('Показывать техническую информацию о потоке в главном окне')
        )
        self.show_stream_info.connect("notify::active", self._on_show_stream_info)
        box.append(self._row(_('Показывать информацию о потоке'), self.show_stream_info))

        # --- одна камера --------------------------------------------------
        box.append(self._section(_('Одна камера')))
        self.camera_label = Gtk.Label(xalign=0, wrap=True)
        self.camera_label.add_css_class("hint")
        box.append(self.camera_label)

        self.focus_auto = Gtk.Switch()
        self.focus_auto.connect("notify::active", self._on_focus_auto)
        box.append(self._row(_('Автофокус'), self.focus_auto))

        self.focus_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.focus_scale.set_draw_value(True)
        self.focus_scale.set_digits(0)
        self.focus_scale.set_value(0)
        self.focus_scale.connect("value-changed", self._on_focus_scale)
        box.append(self._row(_('Ручной фокус, %'), self.focus_scale, expand=True))

        self.focus_status = Gtk.Label(xalign=0, wrap=True)
        self.focus_status.add_css_class("hint")
        box.append(self.focus_status)

        self.profile_dropdown = dropdown([profile_title(key) for key in PROFILE_ORDER])
        self.profile_dropdown.connect("notify::selected", self._on_profile)
        box.append(self._row(_('Профиль'), self.profile_dropdown))

        self.mode_label = Gtk.Label(xalign=0, wrap=True)
        self.mode_label.add_css_class("hint")
        box.append(self.mode_label)

        self.resolution_dropdown = dropdown(["—"])
        self.resolution_dropdown.connect("notify::selected", self._on_resolution)
        box.append(self._row(_('Разрешение'), self.resolution_dropdown))
        self.fps_dropdown = dropdown(["—"])
        self.fps_dropdown.connect("notify::selected", self._on_fps)
        box.append(self._row(_('Частота кадров'), self.fps_dropdown))
        self.format_dropdown = dropdown(["—"])
        self.format_dropdown.connect("notify::selected", self._on_format)
        box.append(self._row(_('Формат камеры'), self.format_dropdown))

        # --- две камеры ---------------------------------------------------
        box.append(self._section(_('Две камеры')))
        self.dual_enabled = Gtk.Switch()
        self.dual_enabled.connect("notify::active", self._on_dual_enabled)
        box.append(self._row(_('Запись с двух камер'), self.dual_enabled))

        self.dual_primary_dropdown = dropdown(["—"])
        self.dual_primary_dropdown.connect("notify::selected", self._on_dual_primary)
        box.append(self._row(_('Основная камера'), self.dual_primary_dropdown))

        self.dual_front_dropdown = dropdown(["—"])
        self.dual_front_dropdown.connect("notify::selected", self._on_dual_front)
        box.append(self._row(_('Фронтальная камера'), self.dual_front_dropdown))

        self.dual_mask_dropdown = dropdown(mask_labels())
        self.dual_mask_dropdown.connect("notify::selected", self._on_dual_mask)
        box.append(self._row(_('Рамка-маска фронтальной камеры'), self.dual_mask_dropdown))

        self.dual_position_dropdown = dropdown(mask_position_labels())
        self.dual_position_dropdown.connect("notify::selected", self._on_dual_position)
        box.append(self._row(_('Положение маски'), self.dual_position_dropdown))

        self.dual_mask_size_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, MIN_MASK_SIZE, MAX_MASK_SIZE, 5
        )
        self.dual_mask_size_scale.set_draw_value(True)
        self.dual_mask_size_scale.set_digits(0)
        self.dual_mask_size_scale.connect("value-changed", self._on_dual_mask_size)
        box.append(
            self._row(
                _('Размер маски фронтальной камеры, %'),
                self.dual_mask_size_scale,
                expand=True,
            )
        )

        self.dual_profile_dropdown = dropdown([profile_title(key) for key in PROFILE_ORDER])
        self.dual_profile_dropdown.connect(
            "notify::selected", lambda widget, param: self._on_mode_profile("dual", widget, param)
        )
        box.append(self._row(_('Профиль'), self.dual_profile_dropdown))
        self.dual_bitrate_spin = Gtk.SpinButton.new_with_range(100, 20000, 100)
        self.dual_bitrate_spin.set_numeric(True)
        self.dual_bitrate_spin.connect(
            "value-changed", lambda widget: self._on_mode_bitrate("dual", widget)
        )
        box.append(self._row(_('Видеобитрейт, Кбит/с'), self.dual_bitrate_spin))

        self.dual_status = Gtk.Label(xalign=0, wrap=True)
        self.dual_status.add_css_class("hint")
        box.append(self.dual_status)

        # --- скринкаст ----------------------------------------------------
        box.append(self._section(_('Скринкаст')))
        self.screencast_status = Gtk.Label(xalign=0, wrap=True)
        self.screencast_status.add_css_class("hint")
        box.append(self.screencast_status)

        self.screencast_camera_enabled = Gtk.Switch()
        self.screencast_camera_enabled.connect(
            "notify::active", self._on_screencast_camera_enabled
        )
        box.append(self._row(_('Показывать веб-камеру в углу'), self.screencast_camera_enabled))

        self.screencast_gif_export = Gtk.Switch()
        self.screencast_gif_export.connect(
            "notify::active", self._on_screencast_gif_export
        )
        box.append(self._row(_('Экспортировать GIF после записи'), self.screencast_gif_export))

        self.screencast_gif_fps_spin = Gtk.SpinButton.new_with_range(5, 30, 1)
        self.screencast_gif_fps_spin.set_numeric(True)
        self.screencast_gif_fps_spin.connect("value-changed", self._on_screencast_gif_fps)
        box.append(self._row(_('Частота кадров GIF'), self.screencast_gif_fps_spin))

        self.screencast_countdown_spin = Gtk.SpinButton.new_with_range(0, 10, 1)
        self.screencast_countdown_spin.set_numeric(True)
        self.screencast_countdown_spin.connect(
            "value-changed", self._on_screencast_countdown
        )
        box.append(
            self._row(_('Обратный отсчёт перед записью, с'), self.screencast_countdown_spin)
        )

        self.screencast_profile_dropdown = dropdown([profile_title(key) for key in PROFILE_ORDER])
        self.screencast_profile_dropdown.connect(
            "notify::selected",
            lambda widget, param: self._on_mode_profile("screencast", widget, param),
        )
        box.append(self._row(_('Профиль'), self.screencast_profile_dropdown))
        self.screencast_bitrate_spin = Gtk.SpinButton.new_with_range(100, 20000, 100)
        self.screencast_bitrate_spin.set_numeric(True)
        self.screencast_bitrate_spin.connect(
            "value-changed", lambda widget: self._on_mode_bitrate("screencast", widget)
        )
        box.append(self._row(_('Видеобитрейт, Кбит/с'), self.screencast_bitrate_spin))

        self.screencast_output_auto = Gtk.Switch()
        self.screencast_output_auto.connect("notify::active", self._on_screencast_output_auto)
        box.append(self._row(_('Разрешение видео: автоматически'), self.screencast_output_auto))

        self.screencast_output_width_spin = Gtk.SpinButton.new_with_range(160, 7680, 2)
        self.screencast_output_width_spin.set_numeric(True)
        self.screencast_output_width_spin.connect("value-changed", self._on_screencast_output_changed)
        box.append(self._row(_('Ширина видео, px'), self.screencast_output_width_spin))

        self.screencast_output_height_spin = Gtk.SpinButton.new_with_range(120, 4320, 2)
        self.screencast_output_height_spin.set_numeric(True)
        self.screencast_output_height_spin.connect("value-changed", self._on_screencast_output_changed)
        box.append(self._row(_('Высота видео, px'), self.screencast_output_height_spin))

        self.screencast_output_fps_dropdown = dropdown([_('Авто'), "24", "25", "30"])
        self.screencast_output_fps_dropdown.connect(
            "notify::selected", self._on_screencast_output_changed
        )
        box.append(self._row(_('Частота кадров видео'), self.screencast_output_fps_dropdown))

        self.screencast_camera_dropdown = dropdown(["—"])
        self.screencast_camera_dropdown.connect("notify::selected", self._on_screencast_camera)
        box.append(self._row(_('Камера в углу'), self.screencast_camera_dropdown))

        self.screencast_camera_auto = Gtk.Switch()
        self.screencast_camera_auto.connect("notify::active", self._on_screencast_camera_auto)
        box.append(self._row(_('Разрешение камеры: автоматически'), self.screencast_camera_auto))

        self.screencast_camera_resolution_dropdown = dropdown(["—"])
        self.screencast_camera_resolution_dropdown.connect(
            "notify::selected", self._on_screencast_camera_resolution
        )
        box.append(self._row(_('Разрешение камеры'), self.screencast_camera_resolution_dropdown))

        self.screencast_camera_fps_dropdown = dropdown([_('Авто')])
        self.screencast_camera_fps_dropdown.connect(
            "notify::selected", self._on_screencast_camera_resolution
        )
        box.append(self._row(_('Частота кадров камеры'), self.screencast_camera_fps_dropdown))

        self.screencast_hint = Gtk.Label(xalign=0, wrap=True)
        self.screencast_hint.add_css_class("hint")
        box.append(self.screencast_hint)

        self.screencast_mask_dropdown = dropdown(mask_labels())
        self.screencast_mask_dropdown.connect("notify::selected", self._on_dual_mask)
        box.append(
            self._row(_('Рамка-маска фронтальной камеры'), self.screencast_mask_dropdown)
        )
        self.screencast_position_dropdown = dropdown(mask_position_labels())
        self.screencast_position_dropdown.connect(
            "notify::selected", self._on_dual_position
        )
        box.append(self._row(_('Положение маски'), self.screencast_position_dropdown))
        self.screencast_mask_size_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, MIN_MASK_SIZE, MAX_MASK_SIZE, 5
        )
        self.screencast_mask_size_scale.set_draw_value(True)
        self.screencast_mask_size_scale.set_digits(0)
        self.screencast_mask_size_scale.connect("value-changed", self._on_dual_mask_size)
        box.append(
            self._row(
                _('Размер маски фронтальной камеры, %'),
                self.screencast_mask_size_scale,
                expand=True,
            )
        )

        # --- запись и файлы -----------------------------------------------
        box.append(self._section(_('Запись и файлы')))
        self.codec_dropdown = dropdown(
            [_('Автоматически (по профилю)'), "H.264", "H.265 (HEVC)", "VP9", "AV1"]
        )
        self.codec_dropdown.connect("notify::selected", self._on_codec)
        box.append(self._row(_('Видеокодек'), self.codec_dropdown))

        self.bitrate_spin = Gtk.SpinButton.new_with_range(100, 20000, 100)
        self.bitrate_spin.set_numeric(True)
        self.bitrate_spin.connect("value-changed", self._on_bitrate)
        box.append(self._row(_('Видеобитрейт, Кбит/с'), self.bitrate_spin))

        self.container_dropdown = dropdown(["MP4", "MKV", "WebM"])
        self.container_dropdown.connect("notify::selected", self._on_container)
        box.append(self._row(_('Контейнер'), self.container_dropdown))

        self.compat_status = Gtk.Label(xalign=0, wrap=True)
        self.compat_status.add_css_class("hint")
        box.append(self.compat_status)

        self.encoder_dropdown = dropdown([_('Автоматически')])
        self.encoder_dropdown.connect("notify::selected", self._on_encoder)
        box.append(self._row(_('Кодировщик'), self.encoder_dropdown))

        self.encoder_status = Gtk.Label(xalign=0, wrap=True)
        self.encoder_status.add_css_class("hint")
        box.append(self.encoder_status)

        folder_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.folder_label = Gtk.Label(xalign=0, hexpand=True, ellipsize=3)
        folder_row.append(self.folder_label)
        self.choose_folder_button = Gtk.Button(label=_('Выбрать…'))
        self.choose_folder_button.connect("clicked", self._on_choose_folder)
        folder_row.append(self.choose_folder_button)
        self.open_folder_button = Gtk.Button(label=_('Открыть папку'))
        self.open_folder_button.connect("clicked", self._on_open_folder)
        folder_row.append(self.open_folder_button)
        box.append(folder_row)

        # --- звук ---------------------------------------------------------
        box.append(self._section(_('Звук')))
        self.audio_enabled = Gtk.Switch()
        self.audio_enabled.connect("notify::active", self._on_audio_enabled)
        box.append(self._row(_('Записывать звук'), self.audio_enabled))

        self.audio_dropdown = dropdown([_('Системный источник по умолчанию')])
        self.audio_dropdown.connect("notify::selected", self._on_audio_device)
        box.append(self._row(_('Микрофон'), self.audio_dropdown))

        self.audio_codec_dropdown = dropdown(["AAC", "Opus"])
        self.audio_codec_dropdown.connect("notify::selected", self._on_audio_codec)
        box.append(self._row(_('Аудиокодек'), self.audio_codec_dropdown))

        self.audio_bitrate_spin = Gtk.SpinButton.new_with_range(32, 512, 16)
        self.audio_bitrate_spin.set_numeric(True)
        self.audio_bitrate_spin.connect("value-changed", self._on_audio_bitrate)
        box.append(self._row(_('Аудиобитрейт, Кбит/с'), self.audio_bitrate_spin))

        self.gain_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 5)
        self.gain_scale.set_draw_value(True)
        self.gain_scale.set_value(100)
        self.gain_scale.connect("value-changed", self._on_gain)
        box.append(self._row(_('Усиление, %'), self.gain_scale, expand=True))

        self.audio_level = level_bar()
        self.audio_level.set_hexpand(True)
        level_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.audio_level_title = Gtk.Label(label=_('Уровень'), xalign=0)
        self._static_labels.append((self.audio_level_title, 'Уровень'))
        level_row.append(self.audio_level_title)
        level_row.append(self.audio_level)
        box.append(level_row)
        self.audio_hint = Gtk.Label(xalign=0, wrap=True)
        self.audio_hint.add_css_class("hint")
        box.append(self.audio_hint)

        # --- эффекты ------------------------------------------------------
        box.append(self._section(_('Эффекты')))
        self.effects_camera_dropdown = dropdown(["—"])
        self.effects_camera_dropdown.connect("notify::selected", self._on_effects_camera)
        box.append(self._row(_('Камера для эффектов'), self.effects_camera_dropdown))
        self.blur_enabled = Gtk.Switch()
        self.blur_enabled.connect("notify::active", self._on_blur_enabled)
        box.append(self._row(_('Размытие фона'), self.blur_enabled))

        self.blur_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.blur_scale.set_draw_value(True)
        self.blur_scale.set_value(50)
        self.blur_scale.connect("value-changed", self._on_blur_strength)
        box.append(self._row(_('Степень размытия'), self.blur_scale, expand=True))

        self.blur_softness = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.blur_softness.set_draw_value(True)
        self.blur_softness.set_value(50)
        self.blur_softness.connect("value-changed", self._on_blur_softness)
        box.append(self._row(_('Мягкость границы'), self.blur_softness, expand=True))

        self.blur_quality = dropdown([_('Высокое'), _('Сбалансированное'), _('Производительность')])
        self.blur_quality.connect("notify::selected", self._on_blur_quality)
        box.append(self._row(_('Качество маски'), self.blur_quality))

        self.blur_status = Gtk.Label(xalign=0, wrap=True)
        self.blur_status.add_css_class("hint")
        box.append(self.blur_status)

        # --- о приложении -------------------------------------------------
        box.append(self._section(_('О приложении')))
        about = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        about.add_css_class("about-block")
        box.append(about)
        self.about_name_label = Gtk.Label(label=str(APP_NAME or "Camera Recorder"), xalign=0)
        self.about_name_label.add_css_class("about-title")
        about.append(self.about_name_label)
        try:
            version_text = str(__version__).strip() or _('недоступна')
        except Exception:  # noqa: BLE001 - версия не должна ломать окно
            version_text = _('недоступна')
        self.about_version_label = Gtk.Label(label=_('Версия {}').format(version_text), xalign=0)
        self.about_version_label.add_css_class("hint")
        about.append(self.about_version_label)
        self.about_description_label = Gtk.Label(
            label=_('Приложение для предпросмотра и записи видео с веб-камеры.'),
            xalign=0,
            wrap=True,
        )
        self.about_description_label.add_css_class("hint")
        about.append(self.about_description_label)
        self.about_link_button = None
        if PROJECT_URL:
            link = Gtk.LinkButton.new_with_label(PROJECT_URL, PROJECT_URL)
            link.set_halign(Gtk.Align.START)
            link.set_tooltip_text(_('Открыть страницу проекта на GitHub в системном браузере'))
            about.append(link)
            self.about_link_button = link
        else:
            self.about_link_label = Gtk.Label(
                label=_('GitHub-страница проекта не указана в метаданных.'),
                xalign=0,
                wrap=True,
            )
            self.about_link_label.add_css_class("hint")
            about.append(self.about_link_label)

        self._language_listener = self._retranslate
        register_listener(self._language_listener)
        self.refresh()
        pilot.setup_settings_window(self)

    def _section(self, text) -> Gtk.Box:
        key = msgid_of(text)
        header_row, label = section_header(key)
        self._static_labels.append((label, key))
        self._section_labels.append((header_row, key))
        return header_row

    def _row(self, text, widget: Gtk.Widget, expand: bool = False) -> Gtk.Box:
        key = msgid_of(text)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("setting-row")
        label = Gtk.Label(label=_(key), xalign=0)
        self._static_labels.append((label, key))
        if expand:
            label.set_valign(Gtk.Align.CENTER)
            widget.set_hexpand(True)
            widget.set_halign(Gtk.Align.FILL)
        else:
            label.set_hexpand(True)
            widget.set_halign(Gtk.Align.END)
        widget.set_valign(Gtk.Align.CENTER)
        row.append(label)
        row.append(widget)
        return row

    # ------------------------------------------------------------------ window
    def _on_close_request(self, *_args) -> bool:
        self._disposed = True
        main = self.main
        self.destroy()
        if getattr(main, "settings_window", None) is self:
            main.settings_window = None
        # Возвращаем клавиатурный фокус главному окну, иначе после закрытия
        # настроек «Пробел» активирует последнюю нажатую кнопку.
        restore = getattr(main, "_restore_main_focus", None)
        if callable(restore):
            restore()
            GLib.idle_add(restore)
        return True

    def _on_destroy(self, *_args) -> None:
        self._disposed = True
        self._pending_profile_key = None
        if self._profile_idle_id:
            GLib.source_remove(self._profile_idle_id)
            self._profile_idle_id = 0
        self._pending_dual_action = None
        if self._dual_action_idle_id:
            GLib.source_remove(self._dual_action_idle_id)
            self._dual_action_idle_id = 0
        self._pending_mask_size = None
        if self._mask_size_timeout_id:
            GLib.source_remove(self._mask_size_timeout_id)
            self._mask_size_timeout_id = 0
        listener = getattr(self, "_language_listener", None)
        if listener is not None:
            unregister_listener(listener)
            self._language_listener = None

    def _retranslate(self) -> None:
        if self._disposed:
            return
        self.set_title(_('Настройки'))
        for label, key in self._static_labels:
            label.set_text(_(key))
        self._updating = True
        try:
            selected = self.language_dropdown.get_selected()
            self.language_dropdown.set_model(
                Gtk.StringList.new([_('Автоматически'), _('Русский'), "English"])
            )
            self.language_dropdown.set_selected(max(0, selected))
            theme_selected = self.theme_dropdown.get_selected()
            self.theme_dropdown.set_model(
                Gtk.StringList.new([_('Автоматически'), _('Светлый'), _('Тёмный')])
            )
            self.theme_dropdown.set_selected(max(0, min(2, theme_selected)))
            quality = self.blur_quality.get_selected()
            self.blur_quality.set_model(
                Gtk.StringList.new(
                    [_('Высокое'), _('Сбалансированное'), _('Производительность')]
                )
            )
            self.blur_quality.set_selected(max(0, min(2, quality)))
        finally:
            self._updating = False
        self.language_hint.set_text(_('Изменение языка применяется сразу.'))
        self.theme_hint.set_text(_('Изменение темы применяется сразу.'))
        self.choose_folder_button.set_label(_('Выбрать…'))
        self.open_folder_button.set_label(_('Открыть папку'))
        self.show_stream_info.set_tooltip_text(
            _('Показывать техническую информацию о потоке в главном окне')
        )
        self.about_version_label.set_text(
            _('Версия {}').format(str(__version__).strip() or _('недоступна'))
        )
        self.about_description_label.set_text(
            _('Приложение для предпросмотра и записи видео с веб-камеры.')
        )
        if self.about_link_button is not None:
            self.about_link_button.set_tooltip_text(
                _('Открыть страницу проекта на GitHub в системном браузере')
            )
        if hasattr(self, "about_link_label"):
            self.about_link_label.set_text(
                _('GitHub-страница проекта не указана в метаданных.')
            )
        self.refresh()

    # ------------------------------------------------------------------ state
    def refresh(self) -> None:
        if self._disposed:
            return
        self._updating = True
        try:
            main = self.main
            config: Config = main.config
            camera = main.camera
            if camera is None:
                self.camera_label.set_text(_('Камера не выбрана'))
            else:
                self.camera_label.set_text(f"{camera.name}\n{camera.detail}")
            stored = config.focus_for(camera.id) if camera else None
            auto_control = camera.focus.auto if camera else None
            manual_control = camera.focus.absolute if camera else None
            auto = stored.auto if stored else bool(camera.focus.auto_enabled) if camera else False
            self.focus_auto.set_sensitive(auto_control is not None)
            self.focus_auto.set_active(bool(auto))
            # При включённом автофокусе ручной контрол в V4L2 неактивен:
            # ползунок показывает состояние, но не отправляет команды.
            self.focus_scale.set_sensitive(manual_control is not None and not auto)
            if camera is None:
                self.focus_scale.set_range(0, 100)
                self.focus_scale.set_value(0)
                self.focus_status.set_text(_('Управление фокусом недоступно: камера не выбрана.'))
            elif manual_control is None:
                self.focus_scale.set_range(0, 100)
                self.focus_scale.set_value(0)
                self.focus_status.set_text(camera.focus.describe())
            else:
                step = max(1, int(manual_control.step))
                self.focus_scale.set_range(manual_control.minimum, manual_control.maximum)
                self.focus_scale.set_increments(
                    step, max(step, (manual_control.maximum - manual_control.minimum) // 10)
                )
                value = None
                display = getattr(main, "focus_display_value", None)
                if callable(display):
                    value = display()
                if value is None:
                    value = manual_control.value
                if value is None:
                    value = manual_control.minimum
                self.focus_scale.set_value(
                    max(manual_control.minimum, min(manual_control.maximum, int(value)))
                )
                status = camera.focus.describe()
                if auto:
                    status += _('; автофокус включён — ручная регулировка недоступна')
                self.focus_status.set_text(status)
            if camera is not None and getattr(camera, "is_screen", False):
                self.focus_auto.set_sensitive(False)
                self.focus_scale.set_sensitive(False)
                self.focus_status.set_text(_('Для трансляции экрана фокус недоступен.'))

            profile_labels = [profile_title(key) for key in PROFILE_ORDER]
            profile_model = self.profile_dropdown.get_model()
            current_labels = (
                [
                    profile_model.get_string(i)
                    for i in range(profile_model.get_n_items())
                ]
                if profile_model is not None
                else []
            )
            if current_labels != profile_labels:
                self.profile_dropdown.set_model(Gtk.StringList.new(profile_labels))
            pending_profile = getattr(main, "_pending_profile", None)
            displayed_profile = normalize_profile(pending_profile or config.profile)
            try:
                profile_index = PROFILE_ORDER.index(displayed_profile)
            except ValueError:
                profile_index = 1
            if self.profile_dropdown.get_selected() != profile_index:
                self.profile_dropdown.set_selected(profile_index)
            self._refresh_mode_label()
            self._refresh_camera_modes()
            self._refresh_compatibility(config)
            try:
                self.language_dropdown.set_selected(
                    self._language_keys.index(normalize_language(config.language))
                )
            except ValueError:
                self.language_dropdown.set_selected(0)
            try:
                self.theme_dropdown.set_selected(
                    self._theme_keys.index(normalize_theme(config.theme))
                )
            except ValueError:
                self.theme_dropdown.set_selected(0)
            effective = current_language()
            native = _('Русский') if effective == "ru" else "English"
            self.language_effective_label.set_text(
                _('Фактический язык: {}').format(native)
            )
            current_minimal = bool(getattr(main, "_minimal", config.minimal_mode))
            self.minimal_mode.set_active(current_minimal)
            self.minimal_percent_scale.set_value(float(config.minimal_window_percent))
            self._update_minimal_hint(config)
            self.bitrate_spin.set_value(config.bitrate_kbps)
            self.audio_bitrate_spin.set_value(config.audio_bitrate_kbps)

            labels = [_('Автоматически')]
            self._encoder_factories = ["auto"]
            current_index = 0
            selected_container = (
                config.container
                if config.container in self._container_keys
                else (self._container_keys[0] if self._container_keys else None)
            )
            allowed_encoders: set[str] = set()
            if selected_container:
                if (
                    config.video_codec != "auto"
                    and config.video_codec in compatibility.available_video_codecs(selected_container)
                ):
                    allowed_encoders = set(
                        compatibility.video_encoders_for(selected_container, config.video_codec)
                    )
                else:
                    for codec in compatibility.available_video_codecs(selected_container):
                        allowed_encoders.update(
                            compatibility.video_encoders_for(selected_container, codec)
                        )
            for index, info in enumerate(main.encoders, start=1):
                if allowed_encoders and info.factory not in allowed_encoders:
                    continue
                labels.append(info.status_label)
                self._encoder_factories.append(info.factory)
                if info.factory == config.encoder:
                    current_index = index
            self.encoder_dropdown.set_model(Gtk.StringList.new(labels))
            self.encoder_dropdown.set_selected(current_index)
            selected = config.encoder if config.encoder != "auto" else _('автоматический выбор')
            if config.encoder not in self._encoder_factories:
                selected += _(' (несовместим с выбранной комбинацией)')
            self.encoder_status.set_text(_('Выбрано: {}; проверка выполняется в фоне.').format(selected))

            self.audio_enabled.set_active(config.audio_enabled)
            self._refresh_audio()
            self.gain_scale.set_value(config.mic_gain)
            self.audio_hint.set_text(
                _('При недоступности микрофона запись продолжится без звука.')
            )

            self.show_stream_info.set_active(bool(config.show_stream_info))
            self.show_stream_info.set_sensitive(True)
            self._refresh_effects(config)

            self._refresh_dual(config)
            self._refresh_screencast(config)
            self._refresh_mode_quality(config)
            self.folder_label.set_text(config.output_dir)
        finally:
            self._updating = False

    def _update_minimal_hint(self, config: Config | None = None) -> None:
        if config is None:
            config = self.main.config
        target = None
        getter = getattr(self.main, "minimal_window_target", None)
        if callable(getter):
            try:
                target = getter()
            except Exception:  # noqa: BLE001
                target = None
        if target is None:
            target = minimal_window_size(config.minimal_window_percent, 1920, 1080)
        self.minimal_hint.set_text(
            _('Окно: {}×{} ({}% от экрана)').format(
                target.width, target.height, config.minimal_window_percent
            )
        )

    def _refresh_effects(self, config: Config) -> None:
        main = self.main
        cameras = list(getattr(main, "cameras", []) or [])
        if not cameras and getattr(main, "camera", None) is not None:
            cameras = [main.camera]
        target_id = None
        getter = getattr(main, "effects_camera_id", None)
        if callable(getter):
            try:
                target_id = getter()
            except Exception:  # noqa: BLE001
                target_id = None
        if target_id is None:
            camera = getattr(main, "camera", None)
            if camera is not None:
                target_id = camera.id
            elif cameras:
                target_id = cameras[0].id
        self._effects_camera_ids = [item.id for item in cameras]
        labels = [_shorten_label(item.label, 28) for item in cameras] or ["—"]
        self.effects_camera_dropdown.set_model(Gtk.StringList.new(labels))
        try:
            selected_index = self._effects_camera_ids.index(target_id)
        except ValueError:
            selected_index = 0
        self.effects_camera_dropdown.set_selected(selected_index if cameras else 0)

        editable = not (
            getattr(main, "recording", False) or getattr(main, "_busy", False)
        )
        self.effects_camera_dropdown.set_sensitive(bool(cameras) and editable)

        snapshot = None
        snapshot_getter = getattr(main, "effects_snapshot", None)
        if callable(snapshot_getter):
            try:
                snapshot = snapshot_getter(target_id)
            except Exception:  # noqa: BLE001
                snapshot = None
        blur_enabled = bool(getattr(snapshot, "blur_enabled", config.blur_enabled))
        blur_strength = int(getattr(snapshot, "blur_strength", config.blur_strength))
        blur_softness = int(getattr(snapshot, "blur_softness", config.blur_softness))
        blur_quality = str(getattr(snapshot, "blur_quality", config.blur_quality))

        self.blur_enabled.set_active(blur_enabled)
        self.blur_scale.set_value(float(blur_strength))
        self.blur_softness.set_value(float(blur_softness))
        self.blur_quality.set_selected(
            {"high": 0, "balanced": 1, "performance": 2}.get(blur_quality, 1)
        )
        available, message = main.blur_status()
        self.blur_enabled.set_sensitive((available or blur_enabled) and editable)
        self.blur_scale.set_sensitive(available and editable)
        self.blur_softness.set_sensitive(available and editable)
        self.blur_quality.set_sensitive(available and editable)
        if available:
            text = _('Доступно: {}').format(message)
        else:
            text = _('Недоступно: {}').format(message)
            if blur_enabled:
                text += _('. Настройка сохранена, но эффект не применён: компоненты размытия недоступны.')
            else:
                text += _('. Установите OpenCV/ONNX Runtime или используйте сборку с vendor-зависимостями.')
        if target_id is not None and cameras:
            selected_camera = next((item for item in cameras if item.id == target_id), None)
            if selected_camera is not None:
                text = _('{}: {}').format(selected_camera.name, text)
        self.blur_status.set_text(text)

    def _current_blur_enabled(self) -> bool:
        getter = getattr(self.main, "effects_snapshot", None)
        if callable(getter):
            try:
                snapshot = getter()
            except Exception:  # noqa: BLE001
                snapshot = None
            if snapshot is not None:
                return bool(getattr(snapshot, "blur_enabled", False))
        return bool(getattr(self.main.config, "blur_enabled", False))

    def _refresh_dual(self, config: Config) -> None:
        main = self.main
        cameras = list(getattr(main, "cameras", []) or [])
        available = len(cameras) >= 2
        preview_busy = bool(
            getattr(main, "_busy", False)
            and getattr(main, "_busy_purpose", "") == "preview"
        )
        editable = not (
            getattr(main, "recording", False)
            or (getattr(main, "_busy", False) and not preview_busy)
        )
        selection = None
        getter = getattr(main, "dual_cameras", None)
        if callable(getter):
            try:
                selection = getter()
            except Exception:  # noqa: BLE001
                selection = None
        if selection is None and available:
            primary = next(
                (item for item in cameras if item.matches(config.dual_primary_camera)),
                None,
            )
            if primary is None:
                current = getattr(main, "camera", None)
                primary = next(
                    (item for item in cameras if current is not None and item.id == current.id),
                    None,
                )
            if primary is None:
                primary = cameras[0]
            front = next(
                (
                    item
                    for item in cameras
                    if item.id != primary.id and item.path != primary.path
                ),
                None,
            )
            selection = (primary, front) if front is not None else None

        self._dual_camera_ids = [camera.id for camera in cameras]
        labels = [_shorten_label(camera.label, 28) for camera in cameras] or ["—"]
        primary_index = 0
        front_index = 0
        if selection is not None:
            primary, front = selection
            if primary.id in self._dual_camera_ids:
                primary_index = self._dual_camera_ids.index(primary.id)
            if front.id in self._dual_camera_ids:
                front_index = self._dual_camera_ids.index(front.id)
        self.dual_primary_dropdown.set_model(Gtk.StringList.new(labels))
        self.dual_primary_dropdown.set_selected(primary_index if cameras else 0)
        self.dual_front_dropdown.set_model(Gtk.StringList.new(labels))
        self.dual_front_dropdown.set_selected(front_index if cameras else 0)
        mask_labels_now = mask_labels() or ["—"]
        position_labels_now = mask_position_labels() or ["—"]
        mask = normalize_mask(config.front_mask)
        mask_index = MASK_ORDER.index(mask) if mask in MASK_ORDER else 0
        position = normalize_mask_position(config.front_mask_position)
        position_index = (
            MASK_POSITION_ORDER.index(position) if position in MASK_POSITION_ORDER else 0
        )
        mask_size_value = float(normalize_mask_size(config.front_mask_size))
        for dropdown_widget in (
            self.dual_mask_dropdown,
            self.screencast_mask_dropdown,
        ):
            dropdown_widget.set_model(Gtk.StringList.new(mask_labels_now))
            dropdown_widget.set_selected(mask_index)
        for dropdown_widget in (
            self.dual_position_dropdown,
            self.screencast_position_dropdown,
        ):
            dropdown_widget.set_model(Gtk.StringList.new(position_labels_now))
            dropdown_widget.set_selected(position_index)
        self.dual_mask_size_scale.set_value(mask_size_value)
        self.screencast_mask_size_scale.set_value(mask_size_value)

        self.dual_enabled.set_active(bool(config.dual_camera_enabled))
        self.dual_enabled.set_sensitive(available and editable)
        for widget in (
            self.dual_primary_dropdown,
            self.dual_front_dropdown,
            self.dual_mask_dropdown,
            self.dual_position_dropdown,
            self.dual_mask_size_scale,
            self.screencast_mask_dropdown,
            self.screencast_position_dropdown,
            self.screencast_mask_size_scale,
        ):
            widget.set_sensitive(available and editable)

        if not cameras:
            self.dual_status.set_text(_('Камеры не найдены.'))
        elif not available:
            self.dual_status.set_text(
                _('Для записи с двух камер подключите вторую камеру.')
            )
        elif config.dual_camera_enabled and selection is not None:
            primary, front = selection
            self.dual_status.set_text(
                _('Основная: {}; фронтальная: {}.').format(primary.name, front.name)
            )
        else:
            self.dual_status.set_text(
                _('Доступно две камеры: включите режим и выберите основную и фронтальную.')
            )

    def _refresh_screencast(self, config: Config) -> None:
        main = self.main
        cameras = list(getattr(main, "cameras", []) or [])
        preview_busy = bool(
            getattr(main, "_busy", False)
            and getattr(main, "_busy_purpose", "") == "preview"
        )
        editable = not (
            getattr(main, "recording", False)
            or (getattr(main, "_busy", False) and not preview_busy)
        )
        plan = getattr(main, "plan", None)
        current_camera = getattr(main, "camera", None)
        if current_camera is not None and getattr(current_camera, "is_screen", False) and plan is not None:
            default_width, default_height = plan.width, plan.height
            default_fps = plan.target_fps
        else:
            default_width, default_height = config.width, config.height
            default_fps = config.fps

        output_auto = (
            config.screencast_output_width is None
            or config.screencast_output_height is None
        )
        self.screencast_output_auto.set_active(output_auto)
        self.screencast_output_auto.set_sensitive(editable)
        self.screencast_output_width_spin.set_value(
            float(config.screencast_output_width or default_width)
        )
        self.screencast_output_height_spin.set_value(
            float(config.screencast_output_height or default_height)
        )
        self.screencast_output_width_spin.set_sensitive(editable and not output_auto)
        self.screencast_output_height_spin.set_sensitive(editable and not output_auto)
        output_fps_model = Gtk.StringList.new([_('Авто'), "24", "25", "30"])
        self.screencast_output_fps_dropdown.set_model(output_fps_model)
        fps_choice = config.screencast_output_fps or default_fps
        fps_strings = ["", "24", "25", "30"]
        fps_index = fps_strings.index(str(fps_choice)) if str(fps_choice) in fps_strings else 0
        self.screencast_output_fps_dropdown.set_selected(fps_index)
        self.screencast_output_fps_dropdown.set_sensitive(editable)

        regular = [item for item in cameras if not getattr(item, "is_screen", False)]
        if not regular and current_camera is not None and not getattr(current_camera, "is_screen", False):
            regular = [current_camera]
        self._screencast_camera_ids = [item.id for item in regular]
        labels = [_shorten_label(item.label, 28) for item in regular] or ["—"]
        self.screencast_camera_dropdown.set_model(Gtk.StringList.new(labels))
        configured = config.dual_front_camera
        selected_index = 0
        for index, item in enumerate(regular):
            if item.id == configured or (configured and item.matches(configured)):
                selected_index = index
                break
        self.screencast_camera_dropdown.set_selected(selected_index if regular else 0)
        selected_camera = regular[selected_index] if regular else None
        modes = list(getattr(selected_camera, "modes", ()) or ())
        self._screencast_camera_modes = modes
        resolutions = sorted(
            {(mode.width, mode.height) for mode in modes},
            key=lambda pair: (pair[0] * pair[1], pair),
        )
        self._screencast_resolutions = resolutions
        resolution_labels = [f"{width}×{height}" for width, height in resolutions] or ["—"]
        self.screencast_camera_resolution_dropdown.set_model(
            Gtk.StringList.new(resolution_labels)
        )
        camera_auto = (
            config.screencast_camera_width is None
            or config.screencast_camera_height is None
        )
        self.screencast_camera_auto.set_active(camera_auto)
        resolution_index = 0
        if not camera_auto:
            requested = (config.screencast_camera_width, config.screencast_camera_height)
            if requested in resolutions:
                resolution_index = resolutions.index(requested)
        self.screencast_camera_resolution_dropdown.set_selected(
            resolution_index if resolutions else 0
        )
        chosen = resolutions[resolution_index] if resolutions else None
        rates = sorted(
            {
                int(mode.fps)
                for mode in modes
                if chosen is not None
                and mode.width == chosen[0]
                and mode.height == chosen[1]
            }
        )
        self._screencast_rates = rates
        camera_fps_labels = [_('Авто')] + [str(rate) for rate in rates]
        self.screencast_camera_fps_dropdown.set_model(
            Gtk.StringList.new(camera_fps_labels)
        )
        camera_fps_index = 0
        if config.screencast_camera_fps in rates:
            camera_fps_index = 1 + rates.index(config.screencast_camera_fps)
        self.screencast_camera_fps_dropdown.set_selected(camera_fps_index)

        camera_enabled = bool(getattr(config, "screencast_camera_enabled", True))
        self.screencast_camera_enabled.set_active(camera_enabled)
        self.screencast_camera_enabled.set_sensitive(editable)
        self.screencast_gif_export.set_active(
            bool(getattr(config, "screencast_gif_export", False))
        )
        self.screencast_gif_export.set_sensitive(editable)
        self.screencast_gif_fps_spin.set_value(
            float(getattr(config, "screencast_gif_fps", 12))
        )
        self.screencast_gif_fps_spin.set_sensitive(
            editable and bool(getattr(config, "screencast_gif_export", False))
        )
        self.screencast_countdown_spin.set_value(
            float(getattr(config, "screencast_countdown_seconds", 3))
        )
        self.screencast_countdown_spin.set_sensitive(editable)
        self.screencast_camera_dropdown.set_sensitive(
            bool(regular) and editable and camera_enabled
        )
        self.screencast_camera_auto.set_sensitive(
            bool(regular) and editable and camera_enabled
        )
        self.screencast_camera_resolution_dropdown.set_sensitive(
            bool(regular) and editable and camera_enabled and not camera_auto
        )
        self.screencast_camera_fps_dropdown.set_sensitive(
            bool(regular) and editable and camera_enabled
        )
        for mask_widget in (
            self.screencast_mask_dropdown,
            self.screencast_position_dropdown,
            self.screencast_mask_size_scale,
        ):
            mask_widget.set_sensitive(
                bool(getattr(main, "cameras", [])) and editable and camera_enabled
            )

        screen = None
        getter = getattr(main, "_screen_camera", None)
        if callable(getter):
            try:
                screen = getter()
            except Exception:  # noqa: BLE001
                screen = None
        if screen is None:
            screen = next(
                (item for item in cameras if getattr(item, "is_screen", False)),
                None,
            )
        if screen is None:
            self.screencast_status.set_text(
                _('Источник экрана не найден. Скринкаст недоступен.')
            )
        else:
            out_width = config.screencast_output_width or default_width
            out_height = config.screencast_output_height or default_height
            out_fps = config.screencast_output_fps or default_fps
            if not camera_enabled:
                camera_name = _('отключена')
                camera_desc = _('только экран')
            else:
                camera_name = selected_camera.name if selected_camera is not None else _('не выбрана')
                if config.screencast_camera_width and config.screencast_camera_height:
                    camera_desc = f"{config.screencast_camera_width}×{config.screencast_camera_height}"
                else:
                    camera_desc = _('авто по размеру рамки')
            self.screencast_status.set_text(
                _('Экран: {}×{}@{}; камера в углу: {} ({}).').format(
                    out_width, out_height, out_fps, camera_name, camera_desc
                )
            )
        self.screencast_hint.set_text(
            _('Для скринкаста разрешение камеры задаёт только её поток; общий битрейт записи не меняется.')
        )

    def _refresh_mode_quality(self, config: Config) -> None:
        for mode_key, profile_widget, bitrate_widget in (
            ("dual", self.dual_profile_dropdown, self.dual_bitrate_spin),
            ("screencast", self.screencast_profile_dropdown, self.screencast_bitrate_spin),
        ):
            stored = config.mode_profile_for(mode_key)
            kind = normalize_profile(stored.kind if stored is not None else config.profile)
            profile_widget.set_model(
                Gtk.StringList.new([profile_title(key) for key in PROFILE_ORDER])
            )
            index = PROFILE_ORDER.index(kind) if kind in PROFILE_ORDER else 1
            profile_widget.set_selected(index)
            bitrate_widget.set_value(
                float(stored.bitrate_kbps if stored is not None else config.bitrate_kbps)
            )

    def _refresh_compatibility(self, config: Config) -> None:
        profile = normalize_profile(config.profile)
        containers = compatibility.available_containers(
            config.video_codec, profile=profile, encoder=config.encoder
        )
        if not containers and config.encoder != "auto":
            containers = compatibility.available_containers(
                config.video_codec, profile=profile, encoder="auto"
            )
        self._container_keys = list(containers)
        container_labels = [
            encoders.container_spec(key).title for key in self._container_keys
        ]
        self.container_dropdown.set_model(
            Gtk.StringList.new(container_labels or ["—"])
        )
        selected_container = (
            config.container
            if config.container in self._container_keys
            else (self._container_keys[0] if self._container_keys else None)
        )
        if selected_container is not None:
            self.container_dropdown.set_selected(
                self._container_keys.index(selected_container)
            )
        else:
            self.container_dropdown.set_selected(0)

        codecs = (
            list(compatibility.available_video_codecs(selected_container))
            if selected_container
            else []
        )
        self._codec_keys = ["auto"] + codecs if codecs else []
        codec_labels = [
            _('Автоматически (по профилю)')
            if key == "auto"
            else compatibility.VIDEO_LABELS.get(key, key)
            for key in self._codec_keys
        ]
        self.codec_dropdown.set_model(Gtk.StringList.new(codec_labels or ["—"]))
        if config.video_codec in self._codec_keys:
            self.codec_dropdown.set_selected(self._codec_keys.index(config.video_codec))
        elif self._codec_keys:
            self.codec_dropdown.set_selected(0)
        else:
            self.codec_dropdown.set_selected(0)

        audio_codes = (
            list(compatibility.available_audio_codecs(selected_container))
            if selected_container
            else []
        )
        self._audio_codec_keys = audio_codes
        audio_labels = [compatibility.AUDIO_LABELS.get(key, key) for key in audio_codes]
        self.audio_codec_dropdown.set_model(
            Gtk.StringList.new(audio_labels or ["—"])
        )
        if config.audio_codec in audio_codes:
            self.audio_codec_dropdown.set_selected(audio_codes.index(config.audio_codec))
        else:
            self.audio_codec_dropdown.set_selected(0)

        if not selected_container:
            result = compatibility.check_compatibility(
                config.container,
                config.video_codec,
                audio_codec=config.audio_codec,
                profile=profile,
                encoder="auto",
            )
            text = result.reason or _('Нет доступных контейнеров GStreamer.')
        elif not self._codec_keys:
            result = compatibility.check_compatibility(
                selected_container,
                "auto",
                profile=profile,
                encoder="auto",
            )
            text = result.reason or (
                _('Нет доступного видеокодека для контейнера {}.').format(encoders.container_spec(selected_container).title)
            )
        elif not audio_codes:
            result = compatibility.resolve_audio(selected_container, "auto")
            text = result.reason or _('Нет доступного аудиокодека GStreamer.')
        else:
            text = _('Доступные контейнеры и кодеки определяются установленными плагинами GStreamer.')
        self.compat_status.set_text(text)

    def _refresh_mode_label(self) -> None:
        camera = self.main.camera
        if camera is None:
            self.mode_label.set_text(_('Камера не выбрана; применяются сохранённые настройки.'))
            return
        plan = getattr(self.main, "plan", None)
        if plan is None:
            self.mode_label.set_text(
                _('Режим не подтверждён. Выберите доступный режим в главном окне.')
            )
            return
        preview = getattr(self.main, "preview", None)
        actual = getattr(preview, "actual_mode", None)
        text = _('Применено: {}×{}@{:g} {}').format(actual.width, actual.height, actual.fps, actual.format) if actual else _('Запланировано: {}').format(plan.label)
        if self.main.config.profile_modified:
            text += _('; профиль изменён вручную (повторный выбор профиля вернёт стандарт)')
        self.mode_label.set_text(text + _('; {} Кбит/с').format(self.main.config.bitrate_kbps))

    def _refresh_camera_modes(self) -> None:
        camera = self.main.camera
        if camera is None:
            self._resolutions, self._formats, self._rates = [], [], []
            self.resolution_dropdown.set_model(Gtk.StringList.new(["—"]))
            self.fps_dropdown.set_model(Gtk.StringList.new(["—"]))
            self.format_dropdown.set_model(Gtk.StringList.new(["—"]))
            return
        modes = list(camera.modes)
        self._resolutions = available_resolutions(modes)
        plan = getattr(self.main, "plan", None)
        width = plan.width if plan else self.main.config.width
        height = plan.height if plan else self.main.config.height
        self.resolution_dropdown.set_model(
            Gtk.StringList.new(
                [f"{w}×{h}" for w, h in self._resolutions] + [_('Другое разрешение…')]
            )
        )
        try:
            self.resolution_dropdown.set_selected(self._resolutions.index((width, height)))
        except ValueError:
            self.resolution_dropdown.set_selected(0)
            if self._resolutions:
                width, height = self._resolutions[0]
        self._formats = available_formats(modes, width, height)
        self.format_dropdown.set_model(Gtk.StringList.new(self._formats or ["—"]))
        current_format = plan.format if plan else self.main.config.format
        if current_format in self._formats:
            self.format_dropdown.set_selected(self._formats.index(current_format))
        else:
            self.format_dropdown.set_selected(0)
            current_format = self._formats[0] if self._formats else ""
        self._rates = available_fps(modes, width, height, current_format)
        self.fps_dropdown.set_model(
            Gtk.StringList.new([str(rate) for rate in self._rates] or ["—"])
        )
        current_fps = plan.capture_fps if plan else self.main.config.fps
        if current_fps in self._rates:
            self.fps_dropdown.set_selected(self._rates.index(current_fps))
        else:
            self.fps_dropdown.set_selected(0)
        editable = not (
            getattr(self.main, "recording", False)
            or getattr(self.main, "_busy", False)
        )
        for widget in (
            self.resolution_dropdown,
            self.fps_dropdown,
            self.format_dropdown,
            self.bitrate_spin,
        ):
            widget.set_sensitive(editable)
        self.codec_dropdown.set_sensitive(editable and bool(self._codec_keys))
        self.container_dropdown.set_sensitive(
            editable and bool(self._container_keys)
        )
        self.audio_codec_dropdown.set_sensitive(
            editable and bool(self._audio_codec_keys)
        )
        self.audio_bitrate_spin.set_sensitive(
            editable and bool(self._audio_codec_keys)
        )

    def _refresh_audio(self) -> None:
        labels = [_('Системный источник по умолчанию')]
        self._audio_ids = [None]
        selected = 0
        for index, device in enumerate(self.main.audio_devices, start=1):
            labels.append(device.label)
            self._audio_ids.append(device.id)
            if device.id == self.main.config.audio_device:
                selected = index
        self.audio_dropdown.set_model(Gtk.StringList.new(labels))
        self.audio_dropdown.set_selected(selected)
        self.audio_dropdown.set_sensitive(self.main.config.audio_enabled)

    def update_level(self, amplitude: float, peak_db: float) -> None:
        if self._disposed:
            return
        self.audio_level.set_value(max(0.0, min(1.0, amplitude)))
        self.audio_hint.set_text(
            _('Пик {:.1f} dBFS').format(peak_db) + (_(' — близко к перегрузке') if peak_db > -1.0 else "")
        )

    # ---------------------------------------------------------------- callbacks
    def _on_minimal_mode(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        active = bool(switch.get_active())
        setter = getattr(self.main, "set_minimal", None)
        if callable(setter):
            setter(active)
        else:
            self.main.config.minimal_mode = active
        if not getattr(self.main, "_busy", False):
            self.refresh()

    def _on_minimal_percent(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        value = int(round(scale.get_value()))
        setter = getattr(self.main, "set_minimal_window_percent", None)
        if callable(setter):
            setter(value)
        else:
            self.main.config.minimal_window_percent = value
            self._update_minimal_hint(self.main.config)

    def _on_dual_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        active = bool(switch.get_active())
        setter = getattr(self.main, "set_dual_camera_enabled", None)
        accepted = True
        if callable(setter):
            accepted = bool(setter(active))
        else:
            if active and len(getattr(self.main, "cameras", []) or []) < 2:
                accepted = False
            else:
                self.main.config.dual_camera_enabled = active
        if not accepted:
            self._updating = True
            switch.set_active(bool(getattr(self.main.config, "dual_camera_enabled", False)))
            self._updating = False
        if not getattr(self.main, "_busy", False):
            self.refresh()

    def _queue_dual_action(self, kind: str, value: str) -> None:
        if self._updating or self._disposed:
            return
        # Не меняем модель и выбранный пункт того же Gtk.DropDown внутри его
        # notify::selected: пересборка модели в этом обработчике блокирует
        # главный цикл GTK. Применяем выбор отложенно.
        self._pending_dual_action = (kind, value)
        if not self._dual_action_idle_id:
            self._dual_action_idle_id = GLib.idle_add(self._apply_pending_dual_action)

    def _apply_pending_dual_action(self) -> bool:
        self._dual_action_idle_id = 0
        pending = self._pending_dual_action
        self._pending_dual_action = None
        if self._disposed or pending is None:
            return False
        kind, value = pending
        setters = {
            "primary": "set_dual_primary_camera",
            "front": "set_dual_front_camera",
            "mask": "set_front_mask",
            "position": "set_front_mask_position",
        }
        setter = getattr(self.main, setters[kind], None)
        accepted = True
        if callable(setter):
            accepted = setter(value)
        else:
            if kind == "primary":
                self.main.config.dual_primary_camera = value
            elif kind == "front":
                self.main.config.dual_front_camera = value
            elif kind == "mask":
                self.main.config.front_mask = value
            else:
                self.main.config.front_mask_position = value
        if not accepted or not getattr(self.main, "_busy", False):
            self.refresh()
        return False

    def _on_dual_primary(self, widget: Gtk.DropDown, _param) -> None:
        index = widget.get_selected()
        if not (0 <= index < len(self._dual_camera_ids)):
            return
        self._queue_dual_action("primary", self._dual_camera_ids[index])

    def _on_dual_front(self, widget: Gtk.DropDown, _param) -> None:
        index = widget.get_selected()
        if not (0 <= index < len(self._dual_camera_ids)):
            return
        self._queue_dual_action("front", self._dual_camera_ids[index])

    def _on_dual_mask(self, widget: Gtk.DropDown, _param) -> None:
        index = widget.get_selected()
        if not (0 <= index < len(MASK_ORDER)):
            return
        self._queue_dual_action("mask", MASK_ORDER[index])

    def _on_dual_position(self, widget: Gtk.DropDown, _param) -> None:
        index = widget.get_selected()
        if not (0 <= index < len(MASK_POSITION_ORDER)):
            return
        self._queue_dual_action("position", MASK_POSITION_ORDER[index])

    def _on_dual_mask_size(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        value = normalize_mask_size(scale.get_value())
        self._pending_mask_size = value
        if self._mask_size_timeout_id:
            GLib.source_remove(self._mask_size_timeout_id)
        self._mask_size_timeout_id = GLib.timeout_add(150, self._apply_pending_mask_size)

    def _apply_pending_mask_size(self) -> bool:
        self._mask_size_timeout_id = 0
        value = self._pending_mask_size
        self._pending_mask_size = None
        if self._disposed or value is None:
            return False
        setter = getattr(self.main, "set_front_mask_size", None)
        accepted = True
        if callable(setter):
            accepted = setter(value)
        else:
            self.main.config.front_mask_size = value
        if not accepted or not getattr(self.main, "_busy", False):
            self.refresh()
        return False

    def _on_focus_auto(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_focus_auto(switch.get_active())

    def _on_focus_scale(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        setter = getattr(self.main, "set_focus_manual_value", None)
        if callable(setter):
            setter(int(round(scale.get_value())))
        else:
            self.main.set_focus_manual_percent(scale.get_value())

    def _on_profile(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(PROFILE_ORDER)):
            return
        # Не меняем модель и состояние того же Gtk.DropDown внутри его
        # notify::selected: это приводит к блокировке GTK main loop.
        self._pending_profile_key = PROFILE_ORDER[index]
        if not self._profile_idle_id:
            self._profile_idle_id = GLib.idle_add(self._apply_pending_profile)

    def _apply_pending_profile(self) -> bool:
        self._profile_idle_id = 0
        key = self._pending_profile_key
        self._pending_profile_key = None
        if self._disposed or key is None:
            return False
        setter = getattr(self.main, "set_profile", None)
        if callable(setter):
            setter(key)
        else:
            self.main.config.profile = key
        if not getattr(self.main, "_busy", False):
            self.refresh()
        return False

    def _on_resolution(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if index == len(self._resolutions):
            self._open_custom_resolution_dialog()
            return
        if not (0 <= index < len(self._resolutions)):
            return
        width, height = self._resolutions[index]
        fmt = self._formats[self.format_dropdown.get_selected()] if self._formats and 0 <= self.format_dropdown.get_selected() < len(self._formats) else ""
        if self.main.camera is not None:
            formats = available_formats(self.main.camera.modes, width, height)
            if fmt not in formats:
                fmt = formats[0] if formats else ""
            rates = available_fps(self.main.camera.modes, width, height, fmt)
            preferred = self.main.plan.capture_fps if self.main.plan else self.main.config.fps
            fps = preferred if preferred in rates else (max([r for r in rates if r <= 30] or rates) if rates else 0)
            if fps:
                self.main.apply_manual_choice(width, height, fps, fmt)
        self.refresh()

    def _open_custom_resolution_dialog(self) -> None:
        camera = getattr(self.main, "camera", None)
        if camera is None:
            self.refresh()
            return
        if getattr(self.main, "recording", False) or getattr(self.main, "_busy", False):
            self.main.show_message(_('Во время записи разрешение изменить нельзя'), error=True)
            self.refresh()
            return
        resolutions = available_resolutions(camera.modes)
        supported = ", ".join(f"{w}×{h}" for w, h in resolutions)
        plan = getattr(self.main, "plan", None)
        dialog = Gtk.Window(title=_('Своё разрешение'), modal=True, transient_for=self)
        dialog.set_default_size(380, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        box.set_margin_start(14)
        box.set_margin_end(14)
        dialog.set_child(box)
        pilot.setup_dialog(dialog)
        hint = Gtk.Label(
            label=_('Камера поддерживает только перечисленные разрешения:\n{}').format(supported),
            xalign=0,
            wrap=True,
        )
        hint.add_css_class("hint")
        box.append(hint)
        width_spin = Gtk.SpinButton.new_with_range(160, 7680, 1)
        height_spin = Gtk.SpinButton.new_with_range(120, 4320, 1)
        width_spin.set_value(plan.width if plan else self.main.config.width)
        height_spin.set_value(plan.height if plan else self.main.config.height)
        box.append(self._row(_('Ширина, px'), width_spin))
        box.append(self._row(_('Высота, px'), height_spin))
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_halign(Gtk.Align.END)
        cancel = Gtk.Button(label=_('Отмена'))
        apply = Gtk.Button(label=_('Применить'))
        apply.add_css_class("suggested-action")
        buttons.append(cancel)
        buttons.append(apply)
        box.append(buttons)

        def close_dialog(*_args):
            if self._custom_dialog is dialog:
                self._custom_dialog = None
            dialog.destroy()

        def on_apply(*_args):
            width = int(width_spin.get_value())
            height = int(height_spin.get_value())
            if (width, height) not in resolutions:
                self.main.show_message(
                    _('Разрешение {}×{} не поддерживается камерой. Доступны: {}').format(width, height, supported),
                    error=True,
                )
                close_dialog()
                self.refresh()
                return
            current_fmt_index = self.format_dropdown.get_selected()
            preferred_fmt = (
                self._formats[current_fmt_index]
                if 0 <= current_fmt_index < len(self._formats)
                else self.main.config.format
            )
            formats = available_formats(camera.modes, width, height)
            fmt = preferred_fmt if preferred_fmt in formats else ("YUYV" if "YUYV" in formats else formats[0])
            rates = available_fps(camera.modes, width, height, fmt)
            current_fps_index = self.fps_dropdown.get_selected()
            preferred_fps = (
                self._rates[current_fps_index]
                if 0 <= current_fps_index < len(self._rates)
                else (plan.capture_fps if plan else self.main.config.fps)
            )
            if preferred_fps in rates:
                fps = preferred_fps
            else:
                reasonable = [rate for rate in rates if rate <= 30]
                fps = max(reasonable or rates)
            close_dialog()
            self.main.apply_manual_choice(width, height, fps, fmt)
            self.refresh()

        cancel.connect("clicked", close_dialog)
        apply.connect("clicked", on_apply)
        dialog.connect("close-request", lambda *_: (close_dialog(), False)[1])
        self._custom_dialog = dialog
        dialog.present()

    def _on_fps(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(self._rates)):
            return
        if self._resolutions and self._formats:
            width, height = self._resolutions[max(0, self.resolution_dropdown.get_selected())]
            fmt = self._formats[max(0, self.format_dropdown.get_selected())]
            self.main.apply_manual_choice(width, height, self._rates[index], fmt)
        self.refresh()

    def _on_format(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if self.main.camera is None or not (0 <= index < len(self._formats)):
            return
        fmt = self._formats[index]
        if not self._resolutions:
            return
        width, height = self._resolutions[max(0, self.resolution_dropdown.get_selected())]
        rates = available_fps(self.main.camera.modes, width, height, fmt)
        if not rates:
            return
        preferred = self.main.plan.capture_fps if self.main.plan else self.main.config.fps
        fps = preferred if preferred in rates else max([r for r in rates if r <= 30] or rates)
        self.main.apply_manual_choice(width, height, fps, fmt)
        self.refresh()

    def _on_codec(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._codec_keys):
            self.main.set_video_codec(self._codec_keys[index])
            self.refresh()

    def _on_bitrate(self, spin: Gtk.SpinButton) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_bitrate_kbps(int(spin.get_value()))
        self._refresh_mode_label()

    def _on_container(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._container_keys):
            self.main.set_container(self._container_keys[index])
            self.refresh()

    def _on_audio_codec(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._audio_codec_keys):
            self.main.set_audio_codec(self._audio_codec_keys[index])
            self.refresh()

    def _on_audio_bitrate(self, spin: Gtk.SpinButton) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_audio_bitrate_kbps(int(spin.get_value()))
        self.refresh()

    def _on_encoder(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._encoder_factories):
            self.main.set_encoder(self._encoder_factories[index])

    def _on_audio_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_audio_enabled(switch.get_active())
        self.audio_dropdown.set_sensitive(switch.get_active())

    def _on_audio_device(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if 0 <= index < len(self._audio_ids):
            self.main.set_audio_device(self._audio_ids[index])

    def _on_gain(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_mic_gain(int(round(scale.get_value())))

    def _on_show_stream_info(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_show_stream_info(bool(switch.get_active()))
        self.refresh()

    def _on_open_folder(self, _button: Gtk.Button) -> None:
        if self._updating or self._disposed:
            return
        opener = getattr(self.main, "open_output_folder", None)
        if callable(opener):
            opener()
            return
        log.warning("открытие папки сохранения недоступно в текущем интерфейсе")

    def _selected_screencast_output_fps(self) -> int | None:
        model = self.screencast_output_fps_dropdown.get_model()
        index = self.screencast_output_fps_dropdown.get_selected()
        if model is None or index < 0 or index >= model.get_n_items():
            return None
        text = model.get_string(index)
        try:
            return int(text)
        except (TypeError, ValueError):
            return None

    def _selected_screencast_resolution(self) -> tuple[int, int] | None:
        index = self.screencast_camera_resolution_dropdown.get_selected()
        if 0 <= index < len(self._screencast_resolutions):
            return self._screencast_resolutions[index]
        return None

    def _selected_screencast_camera_fps(self) -> int | None:
        model = self.screencast_camera_fps_dropdown.get_model()
        index = self.screencast_camera_fps_dropdown.get_selected()
        if model is None or index <= 0 or index >= model.get_n_items():
            return None
        try:
            return int(model.get_string(index))
        except (TypeError, ValueError):
            return None

    def _apply_screencast_output(
        self, width: int | None, height: int | None, fps: int | None
    ) -> None:
        if self._disposed:
            return
        setter = getattr(self.main, "set_screencast_output_resolution", None)
        accepted = True
        if callable(setter):
            accepted = bool(setter(width, height, fps))
        else:
            config = self.main.config
            config.screencast_output_width = width
            config.screencast_output_height = height
            config.screencast_output_fps = fps
        if not accepted or not getattr(self.main, "_busy", False):
            self.refresh()

    def _on_screencast_output_auto(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        auto = bool(switch.get_active())
        self.screencast_output_width_spin.set_sensitive(not auto)
        self.screencast_output_height_spin.set_sensitive(not auto)
        if auto:
            self._apply_screencast_output(
                None, None, self._selected_screencast_output_fps()
            )
        else:
            self._apply_screencast_output(
                int(self.screencast_output_width_spin.get_value()),
                int(self.screencast_output_height_spin.get_value()),
                self._selected_screencast_output_fps(),
            )

    def _on_screencast_output_changed(self, _widget, _param=None) -> None:
        if self._updating or self._disposed:
            return
        auto = bool(self.screencast_output_auto.get_active())
        fps = self._selected_screencast_output_fps()
        if auto:
            if _widget is self.screencast_output_fps_dropdown:
                self._apply_screencast_output(None, None, fps)
            return
        self._apply_screencast_output(
            int(self.screencast_output_width_spin.get_value()),
            int(self.screencast_output_height_spin.get_value()),
            fps,
        )

    def _on_screencast_camera(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(self._screencast_camera_ids)):
            return
        camera_id = self._screencast_camera_ids[index]
        setter = getattr(self.main, "set_dual_front_camera", None)
        accepted = True
        if callable(setter):
            accepted = bool(setter(camera_id))
        else:
            self.main.config.dual_front_camera = camera_id
        if not accepted or not getattr(self.main, "_busy", False):
            self.refresh()

    def _apply_screencast_camera(
        self, width: int | None, height: int | None, fps: int | None
    ) -> None:
        if self._disposed:
            return
        setter = getattr(self.main, "set_screencast_camera_resolution", None)
        accepted = True
        if callable(setter):
            accepted = bool(setter(width, height, fps))
        else:
            config = self.main.config
            config.screencast_camera_width = width
            config.screencast_camera_height = height
            config.screencast_camera_fps = fps
        if not accepted or not getattr(self.main, "_busy", False):
            self.refresh()

    def _on_screencast_camera_auto(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        auto = bool(switch.get_active())
        self.screencast_camera_resolution_dropdown.set_sensitive(not auto)
        fps = self._selected_screencast_camera_fps()
        if auto:
            self._apply_screencast_camera(None, None, fps)
            return
        resolution = self._selected_screencast_resolution()
        if resolution is None:
            self.refresh()
            return
        self._apply_screencast_camera(resolution[0], resolution[1], fps)

    def _on_screencast_camera_resolution(self, _widget, _param=None) -> None:
        if self._updating or self._disposed:
            return
        fps = self._selected_screencast_camera_fps()
        if self.screencast_camera_auto.get_active():
            if _widget is self.screencast_camera_fps_dropdown:
                self._apply_screencast_camera(None, None, fps)
            return
        resolution = self._selected_screencast_resolution()
        if resolution is not None:
            self._apply_screencast_camera(resolution[0], resolution[1], fps)

    def _on_screencast_camera_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        enabled = bool(switch.get_active())
        setter = getattr(self.main, "set_screencast_camera_enabled", None)
        accepted = True
        if callable(setter):
            accepted = bool(setter(enabled))
        else:
            self.main.config.screencast_camera_enabled = enabled
        if not accepted:
            self._updating = True
            switch.set_active(
                bool(getattr(self.main.config, "screencast_camera_enabled", True))
            )
            self._updating = False
        self.refresh()

    def _on_screencast_gif_export(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        enabled = bool(switch.get_active())
        self.screencast_gif_fps_spin.set_sensitive(enabled)
        setter = getattr(self.main, "set_screencast_gif_export", None)
        if callable(setter):
            setter(enabled, int(self.screencast_gif_fps_spin.get_value()))
        else:
            self.main.config.screencast_gif_export = enabled
        self.refresh()

    def _on_screencast_gif_fps(self, spin: Gtk.SpinButton) -> None:
        if self._updating or self._disposed:
            return
        setter = getattr(self.main, "set_screencast_gif_fps", None)
        if callable(setter):
            setter(int(spin.get_value()))
        else:
            self.main.config.screencast_gif_fps = int(spin.get_value())
            self.refresh()

    def _on_screencast_countdown(self, spin: Gtk.SpinButton) -> None:
        if self._updating or self._disposed:
            return
        setter = getattr(self.main, "set_screencast_countdown_seconds", None)
        if callable(setter):
            setter(int(spin.get_value()))
        else:
            self.main.config.screencast_countdown_seconds = int(spin.get_value())
            self.refresh()

    def _on_mode_profile(self, mode_key: str, widget: Gtk.DropDown, _param=None) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(PROFILE_ORDER)):
            return
        setter = getattr(self.main, "set_mode_quality", None)
        if callable(setter):
            setter(mode_key, kind=PROFILE_ORDER[index])
        else:
            self.main.config.profile = PROFILE_ORDER[index]
        if not getattr(self.main, "_busy", False):
            self.refresh()

    def _on_mode_bitrate(self, mode_key: str, spin: Gtk.SpinButton) -> None:
        if self._updating or self._disposed:
            return
        setter = getattr(self.main, "set_mode_quality", None)
        if callable(setter):
            setter(mode_key, bitrate=int(spin.get_value()))
        else:
            self.main.config.bitrate_kbps = int(spin.get_value())
        if not getattr(self.main, "_busy", False):
            self.refresh()

    def _on_effects_camera(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(self._effects_camera_ids)):
            return
        # Не меняем модель и состояние этого же DropDown внутри notify::selected:
        # это приводит к блокировке GTK main loop.
        GLib.idle_add(self._apply_effects_camera_selection, self._effects_camera_ids[index])

    def _apply_effects_camera_selection(self, camera_id: str) -> bool:
        if self._disposed:
            return False
        setter = getattr(self.main, "set_effects_camera", None)
        if callable(setter):
            setter(camera_id)
        if not self._disposed and not getattr(self.main, "_busy", False):
            self.refresh()
        return False

    def _on_blur_enabled(self, switch: Gtk.Switch, _param) -> None:
        if self._updating or self._disposed:
            return
        if not self.main.set_blur_enabled(switch.get_active()):
            self._updating = True
            switch.set_active(self._current_blur_enabled())
            self._updating = False

    def _on_blur_strength(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_blur_strength(int(round(scale.get_value())))

    def _on_blur_softness(self, scale: Gtk.Scale) -> None:
        if self._updating or self._disposed:
            return
        self.main.set_blur_softness(int(round(scale.get_value())))

    def _on_blur_quality(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        quality = ("high", "balanced", "performance")[max(0, min(2, widget.get_selected()))]
        self.main.set_blur_quality(quality)

    def _on_language(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating:
            return
        index = widget.get_selected()
        if not (0 <= index < len(self._language_keys)):
            return
        key = self._language_keys[index]
        # Меняем модель и тексты после выхода из обработчика notify::selected,
        # чтобы избежать реентерабельного изменения GTK-модели.
        GLib.idle_add(self._apply_language_selection, key)

    def _apply_language_selection(self, key: str) -> bool:
        if self._disposed:
            return False
        method = getattr(self.main, "set_language_setting", None)
        if callable(method):
            method(key)
        else:
            self.main.config.language = key
            set_language(key)
            self.refresh()
        return False

    def _on_theme(self, widget: Gtk.DropDown, _param) -> None:
        if self._updating or self._disposed:
            return
        index = widget.get_selected()
        if not (0 <= index < len(self._theme_keys)):
            return
        key = self._theme_keys[index]
        GLib.idle_add(self._apply_theme_selection, key)

    def _apply_theme_selection(self, key: str) -> bool:
        if self._disposed:
            return False
        method = getattr(self.main, "set_theme_setting", None)
        if callable(method):
            method(key)
        else:
            self.main.config.theme = normalize_theme(key)
            try:
                from . import pilot

                pilot.apply_theme(self, self.main.config.theme)
            except Exception:  # noqa: BLE001
                pass
            self.refresh()
        return False

    def _on_choose_folder(self, _button: Gtk.Button) -> None:
        if self._disposed:
            return
        # Gtk.FileDialog появился в GTK 4.10. На более старых GTK4
        # (в том числе в штатном стеке ALT Education 11.2) используем
        # Gtk.FileChooserNative, доступный с GTK 4.0.
        if hasattr(Gtk, "FileDialog"):
            try:
                dialog = Gtk.FileDialog(title=_('Каталог для записей'))
                dialog.select_folder(self, None, self._on_folder_selected)
                return
            except Exception as error:  # noqa: BLE001
                log.warning("Gtk.FileDialog недоступен, используется FileChooserNative: %s", error)
        try:
            dialog = Gtk.FileChooserNative.new(
                _('Каталог для записей'),
                self,
                Gtk.FileChooserAction.SELECT_FOLDER,
                _('Выбрать'),
                _('Отмена'),
            )
            dialog.set_modal(True)
            dialog.connect("response", self._on_folder_native_response)
            self._folder_dialog = dialog
            dialog.show()
        except Exception as error:  # noqa: BLE001
            log.error("Не удалось открыть диалог выбора каталога: %s", error)
            self.main.show_message(_('Не удалось открыть диалог выбора каталога: {}').format(error), error=True)

    def _on_folder_selected(self, dialog: Gtk.FileDialog, result) -> None:
        if self._disposed:
            return
        try:
            folder = dialog.select_folder_finish(result)
        except Exception:  # noqa: BLE001 - отмена выбора
            return
        if folder is not None and not self._disposed:
            path = folder.get_path()
            if path:
                self.main.set_output_dir(path)
                self.folder_label.set_text(path)

    def _on_folder_native_response(self, dialog, response) -> None:
        try:
            if response == Gtk.ResponseType.ACCEPT and not self._disposed:
                folder = dialog.get_file()
                path = folder.get_path() if folder is not None else None
                if path:
                    self.main.set_output_dir(path)
                    self.folder_label.set_text(path)
        finally:
            dialog.destroy()
            if self._folder_dialog is dialog:
                self._folder_dialog = None
