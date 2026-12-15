"""Аудиоустройства ввода."""

from __future__ import annotations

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
            return f"{self.name} (по умолчанию)"
        return self.name

    @property
    def detail(self) -> str:
        parts = [self.device or "default"]
        if self.linked_camera:
            parts.append(f"камера {self.linked_camera}")
        return " · ".join(parts)
