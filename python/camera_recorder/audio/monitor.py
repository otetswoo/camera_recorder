"""Фоновый монитор уровня аудиоисточника для индикации вне записи."""

from __future__ import annotations
from ..i18n import _

import logging
import threading

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from ..video.pipeline import ensure_gst
from .devices import AudioDevice
from .recording import LEVEL_INTERVAL_NS

log = logging.getLogger(__name__)


def _peaks(structure, key: str) -> list[float]:
    value = structure.get_value(key)
    if not isinstance(value, (list, tuple)):
        value = [value]
    result: list[float] = []
    for item in value:
        try:
            result.append(float(item))
        except (TypeError, ValueError):
            continue
    return result


class AudioLevelMonitor:
    """Лёгкий GStreamer pipeline без записи: источник -> level -> fakesink.

    Уровень рассчитывается самим элементом level по реальным аудиоданным
    (peak/rms) и передаётся callback-у из потока GStreamer; вызывающий код
    отвечает за перевод обновления в главный поток GTK.
    """

    def __init__(
        self,
        device: AudioDevice,
        gain_percent: int = 100,
        *,
        on_level=None,
        on_error=None,
    ) -> None:
        ensure_gst()
        self.device = device
        self._gain = max(0, min(200, int(gain_percent)))
        self.on_level = on_level
        self.on_error = on_error
        self.pipeline: Gst.Pipeline | None = None
        self._volume: Gst.Element | None = None
        self._lock = threading.Lock()
        self._active = False
        self._error: str | None = None
        self._last_peak: list[float] = []

    def _make(self, factory: str, name: str) -> Gst.Element:
        element = Gst.ElementFactory.make(factory, name)
        if element is None:
            raise RuntimeError(_('Не найден элемент GStreamer «{}» для индикатора уровня').format(factory))
        return element

    def start(self) -> None:
        factory = self.device.source_factory
        pipeline = Gst.Pipeline.new("audio-level-monitor")
        source = self._make(factory, "monitor-source")
        if self.device.device:
            if source.find_property("device") is None:
                pipeline.set_state(Gst.State.NULL)
                raise RuntimeError(_('Источник {} не поддерживает выбор устройства').format(factory))
            source.set_property("device", self.device.device)
        if source.find_property("do-timestamp") is not None:
            source.set_property("do-timestamp", True)
        convert = self._make("audioconvert", "monitor-convert")
        resample = self._make("audioresample", "monitor-resample")
        filter_ = self._make("capsfilter", "monitor-caps")
        filter_.set_property("caps", Gst.Caps.from_string("audio/x-raw,rate=48000,channels=2"))
        volume = self._make("volume", "monitor-volume")
        volume.set_property("volume", self._gain / 100.0)
        level = self._make("level", "monitor-level")
        level.set_property("interval", LEVEL_INTERVAL_NS)
        level.set_property("post-messages", True)
        sink = self._make("fakesink", "monitor-sink")
        sink.set_property("sync", False)
        sink.set_property("async", False)
        elements = [source, convert, resample, filter_, volume, level, sink]
        for element in elements:
            if not pipeline.add(element):
                pipeline.set_state(Gst.State.NULL)
                raise RuntimeError(_('Не удалось добавить {}').format(element.get_name()))
        for left, right in zip(elements, elements[1:]):
            if not left.link(right):
                pipeline.set_state(Gst.State.NULL)
                raise RuntimeError(_('Не удалось связать {} → {}').format(left.get_name(), right.get_name()))
        bus = pipeline.get_bus()
        bus.set_sync_handler(self._on_bus_message)
        with self._lock:
            self.pipeline = pipeline
            self._volume = volume
            self._active = True
            self._error = None
        result = pipeline.set_state(Gst.State.PLAYING)
        if result == Gst.StateChangeReturn.FAILURE:
            self.stop()
            raise RuntimeError(_('Не удалось запустить монитор уровня аудиоисточника'))
        if result == Gst.StateChangeReturn.ASYNC:
            state_result, state, _pending = pipeline.get_state(2 * Gst.SECOND)
            if state_result == Gst.StateChangeReturn.FAILURE or state != Gst.State.PLAYING:
                self.stop()
                raise RuntimeError(_('Аудиоисточник не перешёл в состояние PLAYING'))
        with self._lock:
            error = self._error
        if error:
            self.stop()
            raise RuntimeError(error)

    def _on_bus_message(self, _bus, message):
        if message.type == Gst.MessageType.ELEMENT:
            structure = message.get_structure()
            if structure is not None and structure.get_name() == "level":
                peaks = _peaks(structure, "peak")
                rms = _peaks(structure, "rms")
                with self._lock:
                    self._last_peak = peaks
                callback = self.on_level
                if callback is not None:
                    try:
                        callback(peaks, rms)
                    except Exception:  # noqa: BLE001 - колбэк не должен ломать поток
                        log.debug("ошибка callback уровня", exc_info=True)
        elif message.type == Gst.MessageType.ERROR:
            error, _debug = message.parse_error()
            with self._lock:
                self._error = error.message
                self._active = False
            callback = self.on_error
            if callback is not None:
                try:
                    callback(error.message)
                except Exception:  # noqa: BLE001
                    log.debug("ошибка callback аудио", exc_info=True)
        return Gst.BusSyncReply.PASS

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active and self.pipeline is not None

    @property
    def error(self) -> str | None:
        with self._lock:
            return self._error

    def set_gain(self, gain_percent: int) -> None:
        gain = max(0, min(200, int(gain_percent)))
        with self._lock:
            self._gain = gain
            volume = self._volume
        if volume is not None:
            try:
                volume.set_property("volume", gain / 100.0)
            except Exception:  # noqa: BLE001
                log.debug("не удалось изменить усиление монитора", exc_info=True)

    def stop(self) -> None:
        with self._lock:
            pipeline = self.pipeline
            self.pipeline = None
            self._volume = None
            self._active = False
        if pipeline is not None:
            try:
                pipeline.set_state(Gst.State.NULL)
            except Exception:  # noqa: BLE001
                log.debug("ошибка остановки монитора уровня", exc_info=True)
