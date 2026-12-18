"""Высокоуровневое управление фокусом конкретной камеры."""

from __future__ import annotations
from ..i18n import _

import logging
import threading

from ..config import StoredFocus
from . import v4l2

log = logging.getLogger(__name__)


class FocusController:
    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()
        self.capabilities = v4l2.FocusCapabilities()

    def refresh(self) -> v4l2.FocusCapabilities:
        with self._lock:
            self.capabilities = v4l2.focus_capabilities(self.path)
        log.info("%s: %s", self.path, self.capabilities.describe())
        return self.capabilities

    def apply(self, stored: StoredFocus | None) -> None:
        if stored is None:
            return
        capabilities = self.capabilities
        try:
            if capabilities.auto is not None:
                v4l2.set_auto_focus(self.path, stored.auto)
            if stored.absolute is not None and capabilities.absolute is not None:
                v4l2.set_absolute_focus(self.path, stored.absolute)
        except OSError as error:
            log.warning("не удалось применить фокус для %s: %s", self.path, error)
            raise

    def set_auto(self, enabled: bool) -> None:
        v4l2.set_auto_focus(self.path, enabled)
        self.refresh()

    def set_manual_percent(self, percent: float) -> int:
        control = self.capabilities.absolute
        if control is None:
            raise v4l2.V4L2Error(95, _('камера не поддерживает ручной фокус'))
        value = control.value_for_percent(percent)
        v4l2.set_absolute_focus(self.path, value)
        self.refresh()
        return value

    def manual_percent(self) -> float:
        return self.capabilities.absolute.percent if self.capabilities.absolute else 0.0

    def supports_auto(self) -> bool:
        return self.capabilities.auto is not None

    def supports_manual(self) -> bool:
        return self.capabilities.absolute is not None
