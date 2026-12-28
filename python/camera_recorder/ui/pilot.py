"""Пилотные визуальные варианты Camera Recorder (A / B / C).

Модуль подключается только при заданной переменной окружения
CAMERA_RECORDER_UI_PILOT=A|B|C и меняет исключительно оформление и
компоновку уже существующих виджетов. Бизнес-логика, настройки,
идентификатор приложения и локализация не затрагиваются.
"""

from __future__ import annotations

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from ..i18n import _  # noqa: E402
from ..config import normalize_theme  # noqa: E402

ENV_VAR = "CAMERA_RECORDER_UI_PILOT"
VARIANTS = ("C",)

_VARIANT_TITLES = {
    "C": "C — современный дизайн",
}

_TOKENS = {
    "C": {
        "bg": "#f2f2f4",
        "surface": "#ffffff",
        "surface_alt": "#f7f7f9",
        "text": "#1d1d1f",
        "muted": "#667085",
        "border": "rgba(15, 23, 42, 0.10)",
        "accent": "#0066cc",
        "red": "#ff3b30",
        "red_hover": "#ff453a",
        "red_active": "#d70015",
        "header_bg": "#f2f2f4",
        "header_border": "transparent",
        "dock_bg": "rgba(28, 28, 30, 0.88)",
        "dock_border": "rgba(255, 255, 255, 0.14)",
        "dock_shadow": "0 8px 26px rgba(0, 0, 0, 0.22)",
        "pick_bg": "#ffffff",
        "chrome_hover": "rgba(0, 0, 0, 0.06)",
        "info_bg": "rgba(20, 20, 22, 0.78)",
        "info_text": "#f5f5f7",
        "status_bg": "rgba(255, 255, 255, 0.96)",
        "status_text": "#1d1d1f",
        "error": "#c4001a",
        "preview_radius": "16px",
        "dock_radius": "999px",
        "group_bg": "#ffffff",
        "group_border": "rgba(15, 23, 42, 0.08)",
        "sheet_bg": "transparent",
        "sidebar_bg": "#eaeaee",
        "nav_active": "rgba(0, 102, 204, 0.12)",
        "nav_hover": "rgba(0, 0, 0, 0.05)",
        "about_bg": "#f7f7f9",
        "record": "54px",
        "record_medium": "46px",
        "record_compact": "40px",
        "record_tiny": "34px",
        "dialog_bg": "#ffffff",
    },
}


def active_variant() -> str | None:
    """Возвращает активный вариант интерфейса.

    C — основной интерфейс приложения. Переменная CAMERA_RECORDER_UI_PILOT
    оставлена для совместимости и отладочного отключения (OFF/0/NONE/BASE).
    """
    value = os.environ.get(ENV_VAR, "").strip().upper()
    if value in ("OFF", "0", "NONE", "BASE", "DISABLED"):
        return None
    if value in VARIANTS:
        return value
    return VARIANTS[0]


def variant_title(variant: str | None = None) -> str:
    return _VARIANT_TITLES.get((variant or active_variant() or "").strip().upper(), "штатный")


_SYSTEM_DARK = None
_LAST_THEME = "auto"


def _system_prefer_dark() -> bool:
    global _SYSTEM_DARK
    if _SYSTEM_DARK is None:
        try:
            settings = Gtk.Settings.get_default()
            _SYSTEM_DARK = bool(settings.get_property("gtk-application-prefer-dark-theme")) if settings is not None else False
        except Exception:  # noqa: BLE001
            _SYSTEM_DARK = False
    return _SYSTEM_DARK


def resolve_theme(theme: str | None) -> str:
    key = normalize_theme(theme)
    if key == "dark":
        return "dark"
    if key == "light":
        return "light"
    return "dark" if _system_prefer_dark() else "light"


def apply_theme(widget, theme: str | None = "auto", variant: str | None = None) -> str:
    """Применяет тему «Авто/Светлая/Тёмная» к окну и системным виджетам GTK."""
    global _LAST_THEME
    key = normalize_theme(theme)
    _LAST_THEME = key
    resolved = resolve_theme(key)
    try:
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", resolved == "dark")
    except Exception:  # noqa: BLE001 - настройка темы не должна ломать запуск
        pass
    if widget is not None:
        for name in ("theme-dark", "theme-light"):
            widget.remove_css_class(name)
        widget.add_css_class("theme-dark" if resolved == "dark" else "theme-light")
    _refresh_after_theme(widget)
    GLib.idle_add(lambda: (_refresh_after_theme(widget), False)[1])
    GLib.timeout_add(120, lambda: (_refresh_after_theme(widget), False)[1])
    return resolved


def _refresh_after_theme(widget) -> None:
    """Перезагружает CSS и перерисовывает окно после смены темы GTK."""
    try:
        from .widgets import refresh_css

        refresh_css()
    except Exception:  # noqa: BLE001 - оформление не должно ронять приложение
        pass
    if widget is not None:
        try:
            widget.queue_resize()
            widget.queue_draw()
        except Exception:  # noqa: BLE001
            pass


def record_state_selector(selector: str, t: dict) -> str:
    """Набор правил кнопки записи: готовность, запись, недоступность."""
    return f"""
{selector} {{
    background-image: none;
    background-color: {t['red']};
    color: #ffffff;
    border: none;
    border-radius: 999px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22);
    padding: 0;
    font-size: 20px;
}}
{selector}:hover {{
    background-image: none;
    background-color: {t['red_hover']};
}}
{selector}:active {{
    background-image: none;
    background-color: {t['red_active']};
}}
{selector}:disabled {{
    background-image: none;
    background-color: rgba(255, 59, 48, 0.38);
    color: rgba(255, 255, 255, 0.72);
    box-shadow: none;
}}
{selector}.recording {{
    background-image: none;
    background-color: {t['red']};
    color: #ffffff;
    box-shadow: 0 0 0 4px rgba(255, 59, 48, 0.24), 0 2px 8px rgba(0, 0, 0, 0.22);
}}
{selector}.recording:hover {{
    background-image: none;
    background-color: {t['red_hover']};
}}
{selector}.recording:active {{
    background-image: none;
    background-color: {t['red_active']};
}}
"""


def pilot_css(variant: str) -> str:
    """CSS выбранного варианта. Загружается после базового CSS."""
    key = variant.strip().upper()
    if key not in _TOKENS:
        return ""
    t = _TOKENS[key]
    v = f".pilot-{key.lower()}"
    dock_align = (
        "border-radius: 0; border-left: none; border-right: none; border-bottom: none;"
        if key == "B"
        else f"border-radius: {t['dock_radius']};"
    )
    group_rules = ""
    if key == "A":
        group_rules = f"""
{v} .settings-group {{
    background-color: transparent;
    border: none;
    border-top: 1px solid {t['border']};
    border-radius: 0;
    padding: 14px 0 0 0;
    margin-top: 4px;
}}
{v} .settings-group-first {{ border-top: none; padding-top: 0; margin-top: 0; }}
"""
    else:
        group_rules = f"""
{v} .settings-group {{
    background-color: {t['group_bg']};
    border: 1px solid {t['group_border']};
    border-radius: 14px;
    padding: 14px 16px;
}}
"""
    sidebar_rules = ""
    if key in ("B", "C"):
        sidebar_rules = f"""
{v} .pilot-sidebar {{
    background-color: {t['sidebar_bg']};
    border-right: 1px solid {t['border']};
    padding: 18px 10px;
    min-width: 196px;
}}
{v} .pilot-sidebar .pilot-nav {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 8px;
    padding: 7px 10px;
    min-height: 30px;
    color: {t['muted']};
}}
{v} .pilot-sidebar .pilot-nav:hover {{
    background-color: {t['nav_hover']};
    color: {t['text']};
}}
{v} .pilot-sidebar .pilot-nav.active {{
    background-color: {t['nav_active']};
    color: {t['text']};
    font-weight: bold;
}}
"""
    base = f"""
/* ---------- {_VARIANT_TITLES[key]} ---------- */
{v}.camera-window {{
    background-color: {t['bg']};
    color: {t['text']};
    font-size: 13px;
}}
{v} .pilot-header {{
    background-color: {t['header_bg']};
    background-image: none;
    border: none;
    border-bottom: 1px solid {t['header_border']};
    box-shadow: none;
    min-height: 46px;
    padding: 2px 8px;
}}
{v} .pilot-header .title {{
    color: {t['text']};
    font-weight: bold;
    font-size: 14px;
}}
{v} .pilot-header .chrome-button {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: {t['muted']};
    min-width: 30px;
    min-height: 30px;
    padding: 4px;
    border-radius: 8px;
}}
{v} .pilot-header .chrome-button:hover {{
    background-color: {t['chrome_hover']};
    color: {t['text']};
}}
{v} .pilot-header .chrome-button:disabled {{
    color: alpha({t['muted']}, 0.45);
}}
{v} .camera-picker button {{
    background-color: {t['pick_bg']};
    background-image: none;
    border: 1px solid {t['border']};
    box-shadow: none;
    border-radius: 8px;
    color: {t['text']};
    min-height: 28px;
    padding: 1px 10px;
    font-weight: bold;
}}
{v} .camera-picker button:hover {{ background-color: {t['chrome_hover']}; }}
{v} .content-clip {{ border-radius: {t['preview_radius']}; }}
{v} .preview-surface {{ background-color: #000000; border-radius: {t['preview_radius']}; }}
{v} .pilot-dock {{
    background-color: {t['dock_bg']};
    background-image: none;
    border: 1px solid {t['dock_border']};
    {dock_align}
    box-shadow: {t['dock_shadow']};
    padding: 8px 14px;
}}
{v} .pilot-info {{
    background-color: {t['info_bg']};
    color: {t['info_text']};
    border: 1px solid {t['border']};
    border-radius: 12px;
    padding: 9px 12px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.16);
}}
{v} .recording-info {{ color: {t['info_text']}; font-size: 12px; }}
{v} .pilot-status {{
    background-color: {t['status_bg']};
    color: {t['status_text']};
    border: 1px solid {t['border']};
    border-radius: 999px;
    padding: 8px 14px;
    font-size: 13px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.16);
}}
{v} .pilot-status.error {{ color: {t['error']}; }}
{v} .record-indicator {{
    color: {t['red']};
    font-size: 15px;
    padding: 3px 8px;
    border-radius: 999px;
    background-color: rgba(255, 59, 48, 0.14);
}}
{v} .mic-icon.mic-idle {{ color: #8ab4f8; }}
{v} .mic-icon.mic-active {{
    color: #ffb86b;
    background-color: rgba(255, 184, 107, 0.18);
}}
{v} .mic-icon.mic-error {{ color: {t['red']}; }}
{record_state_selector(v + ' .record-button', t)}
{v} .record-button {{
    min-width: {t['record']};
    min-height: {t['record']};
    border-radius: 999px;
    font-size: 20px;
}}
{v}.size-medium .record-button {{
    min-width: {t['record_medium']};
    min-height: {t['record_medium']};
    font-size: 18px;
}}
{v}.size-compact .record-button {{
    min-width: {t['record_compact']};
    min-height: {t['record_compact']};
    font-size: 16px;
}}
{v}.size-tiny .record-button {{
    min-width: {t['record_tiny']};
    min-height: {t['record_tiny']};
    font-size: 14px;
}}
{v}.size-medium .pilot-dock {{ padding: 7px 12px; }}
{v}.size-compact .pilot-dock {{ padding: 6px 10px; }}
{v}.size-tiny .pilot-dock {{ padding: 5px 8px; }}
{v} .pilot-minipanel {{
    background-color: {t['dock_bg']};
    border: 1px solid {t['dock_border']};
    border-radius: {t['dock_radius']};
    box-shadow: {t['dock_shadow']};
    padding: 8px 14px;
}}
{v} .floating-panel {{
    background-color: {t['dock_bg']};
    border: 1px solid {t['dock_border']};
    border-radius: {t['dock_radius']};
    box-shadow: {t['dock_shadow']};
}}
{v} .floating-panel .flat {{
    background-color: {t['pick_bg']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 10px;
}}
{v} .floating-panel .record-button {{
    background-color: {t['red']};
    color: #ffffff;
    border: none;
}}
{v} .floating-panel .record-button.recording {{
    background-color: {t['red']};
    color: #ffffff;
}}

/* Настройки */
{v}.pilot-settings {{
    background-color: {t['bg']};
    color: {t['text']};
    font-size: 13px;
}}
{v} .pilot-settings-root {{ background-color: {t['bg']}; }}
{v} .pilot-settings-scroll {{ background-color: {t['bg']}; }}
{v} .settings-sheet {{
    background-color: {t['sheet_bg']};
    color: {t['text']};
    border-radius: 16px;
    padding: 20px 22px;
}}
{v}.pilot-settings label {{ color: {t['text']}; }}
{v}.pilot-settings .hint {{
    color: {t['muted']};
    opacity: 1;
    font-size: 12px;
}}
{v}.pilot-settings .section-title {{
    color: {t['text']};
    font-size: 15px;
    font-weight: bold;
    margin-top: 0;
    margin-bottom: 2px;
}}
{v}.pilot-settings .setting-row {{ padding: 6px 0; min-height: 30px; }}
{v}.pilot-settings .about-block {{
    background-color: {t['about_bg']};
    border: 1px solid {t['border']};
    border-radius: 12px;
    padding: 12px;
}}
{v}.pilot-settings .about-title {{ font-size: 16px; font-weight: bold; }}
{v} .section-icon {{ color: {t['muted']}; }}
{v} .pilot-sidebar .pilot-nav image {{ color: {t['muted']}; }}
{v} .pilot-sidebar .pilot-nav.active image {{ color: {t['text']}; }}
{v}.pilot-settings scale highlight {{ background-color: {t['accent']}; }}
{v}.pilot-settings linkbutton {{ color: {t['accent']}; }}
{group_rules}
{sidebar_rules}

/* Диалоги */
{v}.pilot-dialog {{
    background-color: {t['dialog_bg']};
    color: {t['text']};
}}
{v}.pilot-dialog label {{ color: {t['text']}; }}
{v}.pilot-dialog .hint {{ color: {t['muted']}; opacity: 1; }}
{v}.pilot-dialog button.suggested-action {{
    background-color: {t['accent']};
    background-image: none;
    color: #ffffff;
    border: none;
}}
"""
    return base + _dark_css()


def _dark_css() -> str:
    """Тёмная палитра C при выборе темы «Тёмная» или системной тёмной."""
    c = ".pilot-c.theme-dark"
    return f"""
/* Тёмная тема C */
{c}.camera-window, {c}.pilot-settings {{
    background-color: #111113;
    color: #f5f5f7;
}}
{c} .pilot-header {{
    background-color: #17171a;
    border-bottom: 1px solid rgba(255, 255, 255, 0.10);
}}
{c} .pilot-header .title {{ color: #f5f5f7; }}
{c} .pilot-header .chrome-button {{ color: #a1a1a6; }}
{c} .pilot-header .chrome-button:hover {{
    background-color: rgba(255, 255, 255, 0.08);
    color: #f5f5f7;
}}
{c} .camera-picker button {{
    background-color: #232327;
    color: #f5f5f7;
    border-color: rgba(255, 255, 255, 0.12);
}}
{c} .pilot-info {{
    background-color: rgba(20, 20, 22, 0.82);
    color: #f5f5f7;
    border-color: rgba(255, 255, 255, 0.12);
}}
{c} .recording-info {{ color: #f5f5f7; }}
{c} .pilot-status {{
    background-color: rgba(28, 28, 32, 0.96);
    color: #f5f5f7;
    border-color: rgba(255, 255, 255, 0.12);
}}
{c} .pilot-status.error {{ color: #ff7b72; }}
{c} .save-toast {{
    background-color: #f5f5f7;
    color: #1d1d1f;
    border-color: rgba(0, 0, 0, 0.10);
}}
{c} .pilot-dock, {c} .pilot-minipanel, {c} .floating-panel {{
    background-color: rgba(28, 28, 30, 0.92);
    border-color: rgba(255, 255, 255, 0.14);
}}
{c}.pilot-settings,
{c} .pilot-settings-root,
{c} .pilot-settings-scroll {{ background-color: #111113; }}
{c}.pilot-settings {{ color: #f5f5f7; }}
{c} .settings-sheet {{ background-color: transparent; color: #f5f5f7; }}
{c}.pilot-settings label,
{c} label {{ color: #f5f5f7; }}
{c} .hint {{ color: #a1a1a6; opacity: 1; }}
{c} .section-title {{ color: #f5f5f7; }}
{c} .settings-group {{
    background-color: #1b1b1e;
    border-color: rgba(255, 255, 255, 0.08);
}}
{c} .pilot-sidebar {{
    background-color: #161619;
    border-right-color: rgba(255, 255, 255, 0.10);
}}
{c} .pilot-sidebar .pilot-nav {{ color: #a1a1a6; }}
{c} .pilot-sidebar .pilot-nav:hover {{
    background-color: rgba(255, 255, 255, 0.07);
    color: #f5f5f7;
}}
{c} .pilot-sidebar .pilot-nav.active {{
    background-color: rgba(10, 132, 255, 0.18);
    color: #f5f5f7;
}}
{c} .about-block {{
    background-color: #232328;
    border-color: rgba(255, 255, 255, 0.12);
}}
{c} .about-title {{ color: #f5f5f7; }}
{c} .about-link {{ color: #0a84ff; }}
{c} .section-icon {{ color: #a1a1a6; }}
{c} .pilot-sidebar .pilot-nav image {{ color: #a1a1a6; }}
{c} .pilot-sidebar .pilot-nav.active image {{ color: #f5f5f7; }}
{c}.pilot-dialog {{
    background-color: #1b1b1e;
    color: #f5f5f7;
}}
{c}.pilot-dialog label {{ color: #f5f5f7; }}
{c}.pilot-dialog .hint {{ color: #a1a1a6; opacity: 1; }}
"""


def _add_class(widget, name: str) -> None:
    if widget is not None:
        widget.add_css_class(name)


def setup_main_window(window, theme: str | None = None) -> str | None:
    """Применяет пилотный вариант к главному окну. Возвращает вариант."""
    variant = active_variant()
    if variant is None:
        window._pilot_variant = None
        return None
    if theme is None:
        theme = getattr(getattr(window, "config", None), "theme", "auto")
    apply_theme(window, theme, variant=variant)
    v = variant.lower()
    window.add_css_class(f"pilot-{v}")
    _add_class(window.header, "pilot-header")
    _add_class(window.bottom_bar, "pilot-dock")
    _add_class(window.info_panel, "pilot-info")
    _add_class(window.status_label, "pilot-status")
    _add_class(window.record_button, "pilot-record")
    _add_class(window.camera_dropdown, "camera-picker")
    _add_class(window.settings_button, "chrome-button")
    _add_class(window.minimal_button, "chrome-button")
    _add_class(window.picture, "preview-surface")
    _add_class(window.overlay, "pilot-overlay")
    _add_class(window.minimal_panel, "pilot-minipanel")
    window.bottom_bar.set_halign(Gtk.Align.CENTER)
    window.bottom_bar.set_hexpand(False)
    window._pilot_variant = variant
    return variant


def apply_adaptive_state(window, state: str, scale: float = 1.0) -> None:
    """Вызывается после штатной адаптации, чтобы сохранить геометрию пилота."""
    variant = getattr(window, "_pilot_variant", None)
    if not variant:
        return
    try:
        s = max(0.5, min(1.0, float(scale)))
    except (TypeError, ValueError):
        s = 1.0
    if variant == "C":
        margins = {"large": 24, "medium": 20, "compact": 14, "tiny": 10}
    else:
        margins = {"large": 20, "medium": 16, "compact": 12, "tiny": 8}
    window.bottom_bar.set_halign(Gtk.Align.CENTER)
    window.bottom_bar.set_margin_bottom(max(3, round(margins[state] * s)))
    window.bottom_bar.set_spacing(
        max(2, round({"large": 12, "medium": 10, "compact": 8, "tiny": 6}[state] * s))
    )


def _show_category(window, key: str) -> None:
    """Показывает только выбранную категорию настроек (без длинной прокрутки)."""
    groups = getattr(window, "_pilot_groups", [])
    for group_key, group in groups:
        if isinstance(group, Gtk.Widget):
            group.set_visible(group_key == key)
    keys = getattr(window, "_pilot_nav_keys", [])
    for index, button in enumerate(getattr(window, "_pilot_nav_buttons", [])):
        if index < len(keys) and keys[index] == key:
            button.add_css_class("active")
        else:
            button.remove_css_class("active")
    try:
        adjustment = window.scroller.get_vadjustment()
        if adjustment is not None:
            adjustment.set_value(0.0)
    except Exception:  # noqa: BLE001 - прокрутка не должна ломать окно
        pass


def setup_settings_window(window) -> str | None:
    """Группирует настройки: для B/C — категории с одной страницей за раз."""
    variant = active_variant()
    if variant is None:
        window._pilot_variant = None
        return None
    main_config = getattr(getattr(window, "main", None), "config", None)
    apply_theme(window, getattr(main_config, "theme", "auto"), variant=variant)
    v = variant.lower()
    window.add_css_class("pilot-settings")
    if window.get_titlebar() is None:
        header = Gtk.HeaderBar()
        header.add_css_class("pilot-header")
        title_label = Gtk.Label(label=_("Настройки"))
        title_label.add_css_class("title")
        window._static_labels.append((title_label, "Настройки"))
        header.set_title_widget(title_label)
        window.set_titlebar(header)
    window.add_css_class(f"pilot-{v}")
    window.scroller.add_css_class("pilot-settings-scroll")
    content = window.content_box
    content.add_css_class("settings-sheet")
    window._pilot_variant = variant
    window._pilot_nav_buttons = []
    window._pilot_nav_keys = []
    window._pilot_groups = []

    # children -> группы по заголовкам разделов
    children = []
    child = content.get_first_child()
    while child is not None:
        children.append(child)
        child = child.get_next_sibling()
    for child in children:
        child.unparent()

    section_map = {id(label): key for label, key in window._section_labels}
    groups = []
    current = None
    first = True
    for child in children:
        key = section_map.get(id(child))
        if current is None or key is not None:
            current = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            current.add_css_class("settings-group")
            if first:
                current.add_css_class("settings-group-first")
                first = False
            content.append(current)
            groups.append((key, current))
        current.append(child)

    from .widgets import section_header, section_icon_name

    # Вводный блок (язык и тема) переносим перед «О приложении».
    intro = None
    rest: list[tuple[str | None, Gtk.Widget]] = []
    for key, group in groups:
        if key is None and intro is None:
            header_row, title = section_header("Интерфейс")
            window._static_labels.append((title, "Интерфейс"))
            group.prepend(header_row)
            intro = ("Интерфейс", group)
        else:
            rest.append((key, group))
    about_index = next(
        (i for i, (key, _group) in enumerate(rest) if key == "О приложении"),
        len(rest),
    )
    ordered = rest[:about_index] + ([intro] if intro is not None else []) + rest[about_index:]
    for index, (_key, group) in enumerate(ordered):
        if index == 0:
            group.add_css_class("settings-group-first")
        else:
            group.remove_css_class("settings-group-first")
        if group.get_parent() is not None:
            group.unparent()
        content.append(group)
    window._pilot_groups = ordered

    window.set_default_size(860, 780)
    for _key, group in ordered:
        group.add_css_class("settings-page")
    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    root.add_css_class("pilot-settings-root")
    sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    sidebar.add_css_class("pilot-sidebar")
    sidebar.set_size_request(196, -1)
    root.append(sidebar)

    nav_items = [(key, group) for key, group in ordered if key]
    for key, target in nav_items:
        button = Gtk.Button()
        button.add_css_class("pilot-nav")
        button.set_halign(Gtk.Align.FILL)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Image.new_from_icon_name(section_icon_name(key))
        icon.set_pixel_size(16)
        icon.set_valign(Gtk.Align.CENTER)
        row.append(icon)
        label = Gtk.Label(label=_(key), xalign=0)
        row.append(label)
        button.set_child(row)
        window._static_labels.append((label, key))
        button.connect("clicked", lambda _b, k=key: _show_category(window, k))
        sidebar.append(button)
        window._pilot_nav_buttons.append(button)
        window._pilot_nav_keys.append(key)

    # Прямой ребёнок Gtk.Window не имеет widget-родителя, поэтому снимаем
    # его через set_child(None), а затем переносим в двухколоночный контейнер.
    if window.get_child() is window.scroller:
        window.set_child(None)
    elif window.scroller.get_parent() is not None:
        window.scroller.unparent()
    root.append(window.scroller)
    window.set_child(root)
    if nav_items:
        _show_category(window, nav_items[0][0])
    return variant

def setup_dialog(dialog) -> str | None:
    variant = active_variant()
    if variant is None:
        return None
    apply_theme(dialog, _LAST_THEME, variant=variant)
    if dialog.get_titlebar() is None:
        header = Gtk.HeaderBar()
        header.add_css_class("pilot-header")
        title_label = Gtk.Label(label=dialog.get_title() or _("Настройки"))
        title_label.add_css_class("title")
        header.set_title_widget(title_label)
        dialog.set_titlebar(header)
    dialog.add_css_class("pilot-dialog")
    dialog.add_css_class(f"pilot-{variant.lower()}")
    return variant
