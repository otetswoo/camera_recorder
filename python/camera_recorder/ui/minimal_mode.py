"""Плавающая панель минималистичного режима."""

from __future__ import annotations
from ..i18n import _

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .mic_state import apply_mic_state
from .widgets import format_duration, record_button


class MinimalPanel(Gtk.Box):
    def __init__(self, on_record, on_exit) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.add_css_class("floating-panel")
        self.set_halign(Gtk.Align.END)
        self.set_valign(Gtk.Align.END)
        self.set_margin_end(20)
        self.set_margin_bottom(20)
        self.set_margin_start(20)
        self.set_margin_top(20)

        self._recording = False
        self._scale = 1.0
        self._adaptive_state = "large"
        self.record = record_button()
        self.record.connect("clicked", lambda _button: on_record())
        self.append(self.record)

        self.indicator = Gtk.Label(label="●")
        self.indicator.add_css_class("record-indicator")
        self.indicator.set_visible(False)
        self.append(self.indicator)

        self.audio_icon = Gtk.Image()
        self.audio_icon.set_pixel_size(20)
        apply_mic_state(self.audio_icon, "off", _('Микрофон отключён'))
        self.append(self.audio_icon)

        self.exit = Gtk.Button.new_from_icon_name("window-close-symbolic")
        self.exit.set_tooltip_text(_('Выйти из минималистичного режима (Esc)'))
        self.exit.add_css_class("flat")
        self.exit.connect("clicked", lambda _button: on_exit())
        self.append(self.exit)

    def set_recording(self, recording: bool, elapsed: float = 0.0) -> None:
        self._recording = bool(recording)
        self.indicator.set_visible(recording)
        if recording:
            self.indicator.set_label(f"● {format_duration(elapsed)}")
            self.record.add_css_class("recording")
            self.record.set_label("■")
            self.record.set_tooltip_text(_('Остановить запись'))
        else:
            self.indicator.set_label("●")
            self.record.remove_css_class("recording")
            self.record.set_label("●")
            self.record.set_tooltip_text(_('Начать запись'))

    def retranslate(self) -> None:
        self.exit.set_tooltip_text(_('Выйти из минималистичного режима (Esc)'))
        if self._recording:
            self.record.set_tooltip_text(_('Остановить запись'))
        else:
            self.record.set_tooltip_text(_('Начать запись'))

    def set_audio_state(self, state: str, tooltip: str) -> None:
        apply_mic_state(self.audio_icon, state, tooltip)

    def set_audio(self, active: bool, overloading: bool = False) -> None:
        state = "active" if overloading else ("idle" if active else "off")
        tooltip = _('Микрофон: перегрузка') if overloading else (_('Микрофон включён') if active else _('Микрофон отключён'))
        self.set_audio_state(state, tooltip)

    def set_busy(self, busy: bool) -> None:
        self.record.set_sensitive(not busy)

    def set_adaptive(self, state: str, scale: float | None = None) -> None:
        if scale is not None:
            self._scale = max(0.5, min(1.0, float(scale)))
        self._adaptive_state = state
        s = self._scale
        spacing = {"large": 10, "medium": 8, "compact": 6, "tiny": 4}.get(state, 10)
        margin = {"large": 20, "medium": 16, "compact": 12, "tiny": 8}.get(state, 20)
        self.set_spacing(max(2, round(spacing * s)))
        scaled_margin = max(4, round(margin * s))
        self.set_margin_top(scaled_margin)
        self.set_margin_bottom(scaled_margin)
        self.set_margin_start(scaled_margin)
        self.set_margin_end(scaled_margin)
        self.audio_icon.set_pixel_size(max(12, round(20 * s)))

    def set_scale(self, scale: float) -> None:
        self.set_adaptive(self._adaptive_state, scale)
