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
    if activity:
        return MIC_ACTIVE, _('Микрофон: есть звуковой сигнал')
    if not audio_discovered:
        return MIC_IDLE, _('Микрофон включён, проверка устройства…')
    if monitor_error:
        return MIC_IDLE, _('Микрофон включён; индикация уровня недоступна: {}').format(monitor_error)
    return MIC_IDLE, _('Микрофон включён, ожидание записи')


def apply_mic_state(image, state: str, tooltip: str) -> None:
    """Применяет CSS-класс, иконку и подсказку к Gtk.Image."""
    if state not in MIC_STATES:
        state = MIC_IDLE
    for name in MIC_STATES:
        image.remove_css_class(f"mic-{name}")
    image.add_css_class("mic-icon")
    image.add_css_class(f"mic-{state}")
    from .widgets import resolve_icon_name

    if state == MIC_ACTIVE:
        # Активный сигнал отличается и формой иконки (микрофон с волнами),
        # а не только цветом: так состояние видно в любой теме иконок.
        icon_name = resolve_icon_name(
            "audio-input-microphone-high-symbolic",
            (
                "audio-input-microphone-high",
                "microphone-sensitivity-high-symbolic",
                "microphone-sensitivity-high",
                "audio-input-microphone",
                "audio-input-microphone-symbolic",
                "microphone",
                "microphone-symbolic",
            ),
        )
    elif state == MIC_IDLE:
        icon_name = resolve_icon_name(
            "audio-input-microphone-symbolic",
            (
                "audio-input-microphone",
                "microphone-symbolic",
                "microphone",
            ),
        )
    else:
        icon_name = resolve_icon_name(
            "audio-input-microphone-muted-symbolic",
            (
                "audio-input-microphone-muted",
                "microphone-sensitivity-muted-symbolic",
                "microphone-sensitivity-muted",
                "microphone-muted-symbolic",
                "audio-input-microphone-symbolic",
                "audio-input-microphone",
                "microphone-symbolic",
                "microphone",
            ),
        )
    image.set_from_icon_name(icon_name)
    image.set_tooltip_text(tooltip)
    image.set_visible(True)
