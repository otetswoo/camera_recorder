"""Аудиоустройства ввода."""

from __future__ import annotations
from ..i18n import _

from dataclasses import dataclass


@dataclass(frozen=True)
class AudioDevice:
    id: str
    name: str
    device: str | None
    linked_camera: str | None = None
    is_default: bool = False
    api: str = "pulse"

    @property
    def label(self) -> str:
        if self.is_default:
            return _('{} (по умолчанию)').format(self.name)
        return self.name

    @property
    def source_factory(self) -> str:
        api = (self.api or "pulse").lower()
        if api in ("pulse", "pipewire"):
            return "pulsesrc"
        if api == "alsa":
            return "alsasrc"
        raise ValueError(_('неподдерживаемый API аудиоисточника: {}').format(self.api))

    @property
    def source_label(self) -> str:
        return f"{self.source_factory} ({self.api})"

    @property
    def detail(self) -> str:
        parts = [self.device or "default", self.api]
        if self.linked_camera:
            parts.append(_('камера {}').format(self.linked_camera))
        return " · ".join(parts)
