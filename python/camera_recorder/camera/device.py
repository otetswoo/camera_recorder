"""Модели камеры и её элементов управления."""

from __future__ import annotations

from dataclasses import dataclass, field

from .v4l2 import FocusCapabilities, FocusControl, VideoMode


@dataclass
class CameraDevice:
    id: str
    name: str
    path: str
    nodes: tuple[str, ...] = ()
    driver: str = ""
    vendor_id: str = ""
    product_id: str = ""
    serial: str = ""
    modes: tuple[VideoMode, ...] = ()
    focus: FocusCapabilities = field(default_factory=FocusCapabilities)
    kind: str = "camera"

    @property
    def label(self) -> str:
        return self.name

    @property
    def is_screen(self) -> bool:
        return self.kind == "screen"

    @property
    def detail(self) -> str:
        parts = [self.path]
        if self.vendor_id or self.product_id:
            parts.append(f"{self.vendor_id}:{self.product_id}")
        if self.serial:
            parts.append(f"serial {self.serial}")
        if self.driver:
            parts.append(self.driver)
        return " · ".join(part for part in parts if part)

    @property
    def supported_modes(self) -> tuple[VideoMode, ...]:
        return self.modes

    def matches(self, saved: str | None) -> bool:
        return bool(saved) and (saved == self.id or saved == self.path)

    def has_focus(self) -> bool:
        return self.focus.supported

    def focus_control(self, manual: bool) -> FocusControl | None:
        return self.focus.absolute if manual else self.focus.auto
