"""Состояния компактного индикатора микрофона."""

from __future__ import annotations
from ..i18n import _

MIC_OFF = "off"
MIC_IDLE = "idle"
MIC_ACTIVE = "active"
MIC_ERROR = "error"
MIC_STATES = (MIC_OFF, MIC_IDLE, MIC_ACTIVE, MIC_ERROR)


def mic_state(
    *,
    audio_enabled: bool,
    recording: bool,
    recording_audio: bool = False,
    recording_error: str | None = None,
    audio_discovered: bool = False,
    audio_devices: list | tuple = (),
    audio_discovery_error: str | None = None,
    monitor_error: str | None = None,
    activity: bool = False,
) -> tuple[str, str]:
    """Возвращает (состояние, подсказка) без имитации активности."""
    if not audio_enabled:
        return MIC_OFF, _('Микрофон отключён')
    if recording:
        if not recording_audio:
            reason = recording_error or _('устройство недоступно')
            return MIC_ERROR, _('Ошибка аудиоустройства: {}').format(reason)
        if activity:
            return MIC_ACTIVE, _('Микрофон: есть звуковой сигнал')
        return MIC_IDLE, _('Микрофон включён, звуковой активности нет')
    if audio_discovered and not audio_devices:
        return MIC_ERROR, audio_discovery_error or _('Микрофон не найден')
    if monitor_error:
        return MIC_ERROR, _('Ошибка аудиоустройства: {}').format(monitor_error)
    if activity:
        return MIC_ACTIVE, _('Микрофон: есть звуковой сигнал')
    if not audio_discovered:
        return MIC_IDLE, _('Микрофон включён, проверка устройства…')
    return MIC_IDLE, _('Микрофон включён, ожидание записи')


def apply_mic_state(image, state: str, tooltip: str) -> None:
    """Применяет CSS-класс, иконку и подсказку к Gtk.Image."""
    if state not in MIC_STATES:
        state = MIC_IDLE
    for name in MIC_STATES:
        image.remove_css_class(f"mic-{name}")
    image.add_css_class("mic-icon")
    image.add_css_class(f"mic-{state}")
    active_icon = "audio-input-microphone"
    if state == MIC_ACTIVE:
        icon_name = active_icon
        display = image.get_display() if hasattr(image, "get_display") else None
        if display is not None:
            try:
                import gi
                gi.require_version("Gtk", "4.0")
                from gi.repository import Gtk
                if not Gtk.IconTheme.get_for_display(display).has_icon(active_icon):
                    icon_name = "audio-input-microphone-symbolic"
            except Exception:  # noqa: BLE001
                icon_name = "audio-input-microphone-symbolic"
    elif state == MIC_IDLE:
        icon_name = "audio-input-microphone-symbolic"
    else:
        icon_name = "audio-input-microphone-muted-symbolic"
    image.set_from_icon_name(icon_name)
    image.set_tooltip_text(tooltip)
    image.set_visible(True)
