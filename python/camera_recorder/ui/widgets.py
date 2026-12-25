"""Мелкие виджеты и оформление GTK4."""

from __future__ import annotations
from ..i18n import _

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

CSS = """
.camera-window { background-color: #0b0b0b; }
.preview-picture { background-color: #000000; }
.status-label {
    background-color: alpha(#000000, 0.62);
    color: #ffffff;
    padding: 6px 12px;
    border-radius: 10px;
    font-size: 13px;
}
.info-panel {
    background-color: alpha(#000000, 0.62);
    color: #ffffff;
    padding: 8px 12px;
    border-radius: 10px;
}
.recording-info {
    color: #ffffff;
    font-size: 12px;
}
.info-panel .status-label {
    background-color: transparent;
    padding: 0;
    border-radius: 0;
    font-size: 12px;
    color: #ffd6d6;
}
.info-panel .status-label.error { color: #ff8a8a; }
.size-compact .info-panel { padding: 5px 8px; }
.size-compact .recording-info, .size-compact .info-panel .status-label,
.size-compact .status-label { font-size: 11px; }
.size-tiny .info-panel { padding: 4px 6px; }
.size-tiny .recording-info, .size-tiny .info-panel .status-label,
.size-tiny .status-label { font-size: 10px; }
.status-label.error { color: #ff8a8a; }
.bottom-bar, .floating-panel, .mode-bar {
    background-color: alpha(#2b2b2b, 0.88);
    border: 1px solid alpha(#ffffff, 0.16);
    border-radius: 18px;
    padding: 8px 14px;
    box-shadow: 0 4px 18px alpha(#000000, 0.45);
}
.bottom-bar .flat, .floating-panel .flat {
    background-color: #d9d9d9;
    color: #1a1a1a;
    border: 1px solid alpha(#ffffff, 0.35);
    border-radius: 12px;
    min-width: 34px;
    min-height: 34px;
    padding: 4px 8px;
    box-shadow: none;
}
.bottom-bar .flat:hover, .floating-panel .flat:hover {
    background-color: #ededed;
    color: #101010;
}
.bottom-bar .flat:active, .floating-panel .flat:active {
    background-color: #bfbfbf;
    color: #101010;
}
.bottom-bar .flat:disabled, .floating-panel .flat:disabled {
    background-color: alpha(#d9d9d9, 0.42);
    color: alpha(#1a1a1a, 0.55);
    border-color: alpha(#ffffff, 0.12);
}
.bottom-bar .flat:focus, .floating-panel .flat:focus {
    box-shadow: 0 0 0 2px alpha(#ffffff, 0.9);
}
.bottom-bar .timer-label, .floating-panel .timer-label,
.bottom-bar .mic-label, .floating-panel .mic-label {
    color: #f2f2f2;
}
.bottom-bar .record-indicator, .floating-panel .record-indicator {
    color: #ff6b6b;
}
.record-button {
    min-width: 54px;
    min-height: 54px;
    border-radius: 27px;
    border: none;
    box-shadow: none;
    background-image: none;
    background-color: #c01c28;
    color: #ffffff;
    font-size: 22px;
    padding: 0;
}
.content-clip { border-radius: 14px; }
.minimal-mode .content-clip { border-radius: 16px; }
.rounded-picture { border-radius: 14px; }
.size-medium .record-button {
    min-width: 46px;
    min-height: 46px;
    border-radius: 23px;
    font-size: 18px;
}
.size-compact .record-button {
    min-width: 40px;
    min-height: 40px;
    border-radius: 20px;
    font-size: 16px;
}
.size-tiny .record-button {
    min-width: 34px;
    min-height: 34px;
    border-radius: 17px;
    font-size: 14px;
}
.size-medium .bottom-bar { padding: 6px 10px; }
.size-compact .bottom-bar { padding: 4px 8px; }
.size-tiny .bottom-bar { padding: 3px 6px; }
.size-medium .floating-panel { padding: 6px 10px; }
.size-compact .floating-panel { padding: 4px 8px; }
.size-tiny .floating-panel { padding: 3px 6px; }
.size-medium .bottom-bar .flat, .size-medium .floating-panel .flat {
    min-width: 30px;
    min-height: 30px;
    padding: 2px 6px;
}
.size-compact .bottom-bar .flat, .size-compact .floating-panel .flat {
    min-width: 26px;
    min-height: 26px;
    padding: 1px 5px;
}
.size-tiny .bottom-bar .flat, .size-tiny .floating-panel .flat {
    min-width: 24px;
    min-height: 24px;
    padding: 1px 4px;
}
.size-compact .timer-label { font-size: 14px; }
.size-tiny .timer-label { font-size: 13px; }
.size-compact .mic-label { font-size: 11px; }
.record-button:hover { background-image: none; background-color: #e01b24; }
.record-button:active { background-image: none; background-color: #a51a23; }
.record-button:disabled { background-image: none; background-color: alpha(#c01c28, 0.45); color: alpha(#ffffff, 0.7); }
.record-button.recording { background-image: none; background-color: #777777; }
.record-button.recording:hover { background-image: none; background-color: #8a8a8a; }
.timer-label { font-size: 16px; font-feature-settings: "tnum"; }
.record-indicator { color: #ff4d4d; font-size: 18px; }
.level-bar { min-height: 10px; }
.mic-label { font-size: 12px; }
.section-title { font-weight: bold; margin-top: 8px; }
.hint { font-size: 12px; opacity: 0.7; }
.mic-icon {
    color: alpha(#ffffff, 0.45);
    padding: 2px;
    border-radius: 999px;
}
.mic-icon.mic-off { color: alpha(#ffffff, 0.45); }
.mic-icon.mic-idle { color: #8ab4f8; }
.mic-icon.mic-active {
    color: #ffb86b;
    background-color: alpha(#ffb86b, 0.16);
}
.mic-icon.mic-error { color: #ff6b6b; }
.overlay-status { margin: 12px; }
.mode-bar { padding: 8px 12px; }
.mode-bar label { color: #f2f2f2; font-size: 12px; }
.mode-bar .mode-caption { opacity: 0.8; }
.about-block {
    border: 1px solid alpha(#000000, 0.16);
    border-radius: 12px;
    padding: 12px;
}
.about-title { font-weight: bold; font-size: 16px; }
.save-toast {
    background-color: alpha(#1d1d1f, 0.94);
    color: #ffffff;
    padding: 10px 16px;
    border-radius: 12px;
    border: 1px solid alpha(#ffffff, 0.14);
    font-size: 13px;
    box-shadow: 0 6px 24px alpha(#000000, 0.30);
}
.record-indicator { font-feature-settings: "tnum"; }
"""


_css_provider = None


def install_css() -> None:
    """Загружает (или перезагружает) базовый и пилотный CSS одним провайдером."""
    global _css_provider
    from .pilot import active_variant, pilot_css

    css = CSS
    variant = active_variant()
    if variant:
        css = CSS + "\n" + pilot_css(variant)
    display = Gdk.Display.get_default()
    if display is None:
        return
    if _css_provider is None:
        _css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            display, _css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    _css_provider.load_from_data(css.encode("utf-8"))


def refresh_css() -> None:
    """Перезагружает CSS после смены темы, чтобы не оставалось старых цветов."""
    install_css()


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


_ICON_FALLBACKS = {
    "view-fullscreen-symbolic": (
        "view-fullscreen",
        "zoom-fit-best-symbolic",
        "view-restore-symbolic",
    ),
    "emblem-system-symbolic": ("emblem-system",),
}


def resolve_icon_name(icon_name: str, fallbacks: tuple[str, ...] = ()) -> str:
    """Выбирает первую доступную иконку в текущей теме, чтобы не было заглушек."""
    display = Gdk.Display.get_default()
    if display is None:
        return icon_name
    try:
        theme = Gtk.IconTheme.get_for_display(display)
    except Exception:  # noqa: BLE001 - тема может быть недоступна до инициализации
        return icon_name
    for name in (icon_name,) + tuple(fallbacks):
        try:
            if theme.has_icon(name):
                return name
        except Exception:  # noqa: BLE001
            continue
    return icon_name


def icon_button(icon_name: str, tooltip: str) -> Gtk.Button:
    resolved = resolve_icon_name(icon_name, _ICON_FALLBACKS.get(icon_name, ()))
    button = Gtk.Button.new_from_icon_name(resolved)
    button.set_tooltip_text(tooltip)
    button.add_css_class("flat")
    return button


def record_button() -> Gtk.Button:
    button = Gtk.Button(label="●")
    button.add_css_class("record-button")
    button.set_tooltip_text(_('Начать запись'))
    return button


def level_bar() -> Gtk.LevelBar:
    bar = Gtk.LevelBar.new_for_interval(0, 1)
    bar.set_mode(Gtk.LevelBarMode.CONTINUOUS)
    bar.set_value(0)
    bar.add_css_class("level-bar")
    bar.set_valign(Gtk.Align.CENTER)
    bar.set_vexpand(False)
    return bar


def dropdown(labels: list[str]) -> Gtk.DropDown:
    return Gtk.DropDown.new_from_strings(labels)


def section(title: str) -> Gtk.Label:
    label = Gtk.Label(label=title, xalign=0)
    label.add_css_class("section-title")
    return label


_SECTION_ICONS: dict[str, tuple[str, ...]] = {
    "Интерфейс": (
        "preferences-desktop-theme-symbolic",
        "applications-graphics-symbolic",
        "applications-graphics",
        "emblem-system-symbolic",
        "emblem-system",
    ),
    "Камера": (
        "camera-web-symbolic",
        "camera-web",
        "camera-video-symbolic",
        "camera-video",
        "camera-photo-symbolic",
        "camera-photo",
    ),
    "Запись": (
        "media-record-symbolic",
        "media-record",
        "gtk-media-record",
        "media-circle-symbolic",
    ),
    "Звук": (
        "audio-input-microphone-symbolic",
        "audio-input-microphone",
        "audio-volume-high-symbolic",
        "audio-volume-high",
    ),
    "Эффекты изображения": (
        "image-effects-symbolic",
        "applications-graphics-symbolic",
        "applications-graphics",
        "image-x-generic-symbolic",
        "image-x-generic",
    ),
    "Файлы": (
        "folder-symbolic",
        "folder",
        "document-open-symbolic",
        "document-open",
    ),
    "Диагностика": (
        "dialog-information-symbolic",
        "dialog-information",
        "utilities-system-monitor-symbolic",
        "utilities-system-monitor",
    ),
    "О приложении": (
        "help-about-symbolic",
        "help-about",
        "dialog-information-symbolic",
        "dialog-information",
    ),
}


def section_icon_name(key: str) -> str:
    """Иконка для раздела настроек: первый доступный вариант темы."""
    candidates = _SECTION_ICONS.get(key, ("emblem-system-symbolic", "emblem-system"))
    return resolve_icon_name(candidates[0], candidates[1:])


def section_header(key: str) -> tuple[Gtk.Box, Gtk.Label]:
    """Заголовок раздела настроек с иконкой. Возвращает (контейнер, подпись)."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    icon = Gtk.Image.new_from_icon_name(section_icon_name(key))
    icon.set_pixel_size(16)
    icon.add_css_class("section-icon")
    icon.set_valign(Gtk.Align.CENTER)
    row.append(icon)
    label = Gtk.Label(label=_(key), xalign=0)
    label.add_css_class("section-title")
    row.append(label)
    return row, label
