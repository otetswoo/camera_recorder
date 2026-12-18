"""Асинхронное управление фокусом: V4L2 не блокирует GTK MainLoop."""

from __future__ import annotations
from ..i18n import _

import logging
import queue
import threading

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib  # noqa: E402

from ..config import StoredFocus
from . import v4l2

log = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 4.0


class _Request:
    __slots__ = ("kind", "value", "generation", "callback", "timeout_id")

    def __init__(self, kind: str, value, generation: int, callback) -> None:
        self.kind = kind
        self.value = value
        self.generation = generation
        self.callback = callback
        self.timeout_id = 0


class FocusWorker:
    """Один фоновый поток для всех ioctl фокуса.

    Результаты доставляются в GTK-поток через GLib.idle_add. Каждый запрос
    получает поколение; устаревшие результаты отбрасываются, поэтому быстрые
    повторные переключения заканчиваются состоянием последнего запроса.
    """

    def __init__(self, path: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.path = path
        self.timeout = timeout
        self._queue: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._generation = 0
        self._closed = False
        self._thread = threading.Thread(
            target=self._run,
            name="camera-focus",
            daemon=True,
        )
        self._thread.start()

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        """Прекращает приём запросов, не дожидаясь текущего ioctl."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._generation += 1
        self._queue.put(None)

    def read(self, callback) -> None:
        self._submit("read", None, callback)

    def set_auto(self, enabled: bool, callback) -> None:
        self._submit("auto", bool(enabled), callback)

    def set_manual(self, percent: float, callback) -> None:
        """Совместимый вызов: значение задаётся в процентах диапазона камеры."""
        self._submit("manual_percent", float(percent), callback)

    def set_manual_value(self, value: int, callback) -> None:
        """Задаёт абсолютное значение V4L2 (например, 100..800)."""
        self._submit("manual", int(value), callback)

    def apply(self, stored: StoredFocus, callback) -> None:
        self._submit("apply", stored, callback)

    # ---------------------------------------------------------------- internals
    def _submit(self, kind: str, value, callback) -> None:
        with self._lock:
            if self._closed:
                return
            self._generation += 1
            request = _Request(kind, value, self._generation, callback)
            timeout_ms = max(1, int(self.timeout * 1000))
            request.timeout_id = GLib.timeout_add(timeout_ms, self._on_timeout, request)
            self._queue.put(request)

    def _on_timeout(self, request: _Request) -> bool:
        with self._lock:
            if self._closed or request.generation != self._generation:
                request.timeout_id = 0
                return False
            self._generation += 1
            request.timeout_id = 0
        log.warning("%s: операция фокуса не завершилась за %.1f с", self.path, self.timeout)
        self._deliver(
            request,
            None,
            v4l2.V4L2Error(
                110,
                _('камера не ответила за {:.0f} с; окно остаётся управляемым').format(self.timeout),
            ),
        )
        return False

    def _run(self) -> None:
        while True:
            request = self._queue.get()
            if request is None:
                return
            with self._lock:
                if self._closed or request.generation != self._generation:
                    continue
            result = None
            error = None
            try:
                result = self._execute(request.kind, request.value)
            except Exception as exception:  # noqa: BLE001 - ошибка уходит в UI
                error = exception
            GLib.idle_add(self._finish, request, result, error)

    def _finish(self, request: _Request, result, error) -> bool:
        with self._lock:
            if self._closed or request.generation != self._generation:
                return False
            timeout_id = request.timeout_id
            request.timeout_id = 0
        if timeout_id:
            GLib.source_remove(timeout_id)
        self._deliver(request, result, error)
        return False

    def _deliver(self, request: _Request, result, error) -> None:
        callback = request.callback
        if callback is None:
            return
        try:
            callback(result, error)
        except Exception:  # noqa: BLE001 - обработчик UI не должен ронять поток
            log.exception("обработчик результата фокуса завершился ошибкой")

    def _execute(self, kind: str, value):
        if kind == "read":
            return v4l2.focus_capabilities(self.path)
        if kind == "auto":
            v4l2.set_auto_focus(self.path, bool(value))
            return v4l2.focus_capabilities(self.path)
        if kind in ("manual", "manual_percent"):
            capabilities = v4l2.focus_capabilities(self.path)
            control = capabilities.absolute
            if control is None:
                raise v4l2.V4L2Error(95, _('камера не поддерживает ручной фокус'))
            if capabilities.auto is not None:
                try:
                    v4l2.set_auto_focus(self.path, False)
                except OSError as error:
                    log.warning("%s: не удалось выключить автофокус: %s", self.path, error)
            if kind == "manual_percent":
                target = control.value_for_percent(float(value))
            else:
                target = max(control.minimum, min(control.maximum, int(value)))
                step = max(1, control.step)
                target = control.minimum + round((target - control.minimum) / step) * step
                target = max(control.minimum, min(control.maximum, target))
            v4l2.set_absolute_focus(self.path, target)
            # Читаем состояние после ioctl: камера могла скорректировать значение.
            return v4l2.focus_capabilities(self.path)
        if kind == "apply":
            stored: StoredFocus = value
            capabilities = v4l2.focus_capabilities(self.path)
            if capabilities.auto is not None:
                v4l2.set_auto_focus(self.path, stored.auto)
            # При включённом автофокусе ручной контрол обычно неактивен:
            # не отправляем заведомо отклоняемый ioctl.
            if (
                not stored.auto
                and stored.absolute is not None
                and capabilities.absolute is not None
            ):
                v4l2.set_absolute_focus(self.path, stored.absolute)
            return v4l2.focus_capabilities(self.path)
        raise ValueError(_('неизвестная операция фокуса: {}').format(kind))
