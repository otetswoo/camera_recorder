"""Аудиоветка GStreamer для записи AAC."""

from __future__ import annotations
from ..i18n import _

import logging
import math
from dataclasses import dataclass

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from .devices import AudioDevice

log = logging.getLogger(__name__)

LEVEL_INTERVAL_NS = 100_000_000
AUDIO_QUEUE_TIME_NS = 5_000_000_000
LEVEL_FLOOR_DB = -60.0


def db_to_amplitude(db: float) -> float:
    """dBFS → 0..1 с отсечкой низкого уровня и защитой от NaN."""
    try:
        value = float(db)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(value) or value <= LEVEL_FLOOR_DB:
        return 0.0
    if value >= 0.0:
        return 1.0
    return 10.0 ** (value / 20.0)


def peaks_to_amplitude(peaks: float | list[float] | tuple[float, ...] | None) -> float:
    """Пиковые значения из сообщения GStreamer level (дБ) → амплитуда 0..1.

    Пустой список и нечисловые/NaN значения трактуются как тишина: потеря
    сигнала не должна оставлять на индикаторе последний уровень.
    """
    if isinstance(peaks, (int, float)):
        values = [peaks]
    else:
        values = list(peaks or ())
    finite = []
    for value in values:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            finite.append(number)
    if not finite:
        return 0.0
    return db_to_amplitude(max(finite))


@dataclass
class AudioBranch:
    elements: list[Gst.Element]
    queue: Gst.Element
    level: Gst.Element
    parser: Gst.Element


def _make_audio_encoder(codec: str = "aac", bitrate_kbps: int = 128) -> tuple[Gst.Element, Gst.Element]:
    from ..video.encoders import AUDIO_ENCODERS

    codec = (codec or "aac").lower()
    bitrate = max(32, int(bitrate_kbps)) * 1000
    for factory, _title, parser_name, _scale in AUDIO_ENCODERS.get(codec, ()):
        element = Gst.ElementFactory.make(factory, "audio-encoder")
        parser = Gst.ElementFactory.make(parser_name, "audio-parser")
        if element is None or parser is None:
            continue
        if element.find_property("bitrate") is not None:
            try:
                element.set_property("bitrate", bitrate)
            except (TypeError, ValueError):
                pass
        return element, parser
    raise RuntimeError(_('Не найден {}-кодировщик или парсер GStreamer').format(codec.upper()))


def build_audio_branch(
    pipeline: Gst.Pipeline,
    device: AudioDevice,
    gain_percent: int,
    mux: Gst.Element,
    *,
    codec: str = "aac",
    bitrate_kbps: int = 128,
) -> AudioBranch:
    try:
        factory = device.source_factory
    except ValueError as error:
        raise RuntimeError(str(error)) from error
    source = Gst.ElementFactory.make(factory, "audio-source")
    if source is None:
        raise RuntimeError(
            _('Не найден GStreamer-элемент {} для аудиоисточника {}; установите gst-plugins-base1.0 (ALT) или gstreamer1.0-plugins-base (Debian/Ubuntu)').format(factory, device.api)
        )
    if device.device:
        if source.find_property("device") is None:
            raise RuntimeError(_('Источник {} не поддерживает выбор устройства').format(factory))
        source.set_property("device", device.device)
    if source.find_property("do-timestamp") is not None:
        source.set_property("do-timestamp", True)

    convert = Gst.ElementFactory.make("audioconvert", "audio-convert")
    resample = Gst.ElementFactory.make("audioresample", "audio-resample")
    filter_ = Gst.ElementFactory.make("capsfilter", "audio-caps")
    volume = Gst.ElementFactory.make("volume", "audio-volume")
    level = Gst.ElementFactory.make("level", "audio-level")
    encoder, parser = _make_audio_encoder(codec, bitrate_kbps)
    queue = Gst.ElementFactory.make("queue", "audio-queue")
    named_elements = (
        ("audioconvert", convert),
        ("audioresample", resample),
        ("capsfilter", filter_),
        ("volume", volume),
        ("level", level),
        ("audio-parser", parser),
        ("queue", queue),
    )
    missing = [name for name, element in named_elements if element is None]
    if missing:
        raise RuntimeError(
            _('Не хватает элементов аудиоветки GStreamer: ') + ", ".join(missing)
        )

    filter_.set_property("caps", Gst.Caps.from_string("audio/x-raw,rate=48000,channels=2"))
    volume.set_property("volume", max(0, min(200, gain_percent)) / 100.0)
    level.set_property("interval", LEVEL_INTERVAL_NS)
    level.set_property("post-messages", True)
    # Очередь ограничена временем, а не числом сжатых кадров: 4 AAC-кадра
    # (~85 мс) не покрывают паузы видеоветви/mux. На реальной камере
    # (1280x720 MJPG + x264enc) паузы достигали ~3.5 с; заполненная очередь
    # блокировала поток pulsesrc/alsasrc, и источник терял захваченные
    # данные. 5 с покрывают измеренные паузы; для сжатого AAC это десятки
    # килобайт, а при нормальной работе очередь не добавляет задержки.
    queue.set_property("max-size-buffers", 0)
    queue.set_property("max-size-bytes", 0)
    queue.set_property("max-size-time", AUDIO_QUEUE_TIME_NS)
    queue.set_property("leaky", 0)

    elements = [source, convert, resample, filter_, volume, level, encoder, parser, queue]
    audio_pad = None
    try:
        for element in elements:
            if not pipeline.add(element):
                raise RuntimeError(_('не удалось добавить {}').format(element.get_name()))
        for left, right in zip(elements, elements[1:]):
            if not left.link(right):
                raise RuntimeError(_('не удалось связать {} → {}').format(left.get_name(), right.get_name()))

        try:
            audio_pad = mux.request_pad_simple("audio_%u")
        except Exception:
            audio_pad = None
        if audio_pad is not None:
            if queue.get_static_pad("src").link(audio_pad) != Gst.PadLinkReturn.OK:
                raise RuntimeError(_('не удалось подключить звук {} к {}').format(codec, mux.get_factory().get_name()))
        elif not queue.link(mux):
            raise RuntimeError(_('не удалось подключить звук {} к {}').format(codec, mux.get_factory().get_name()))

        for element in elements:
            element.sync_state_with_parent()
    except Exception:
        _cleanup_audio_branch(pipeline, elements, queue, mux, audio_pad)
        raise
    return AudioBranch(elements=elements, queue=queue, level=level, parser=parser)


def _cleanup_audio_branch(
    pipeline: Gst.Pipeline,
    elements: list[Gst.Element],
    queue: Gst.Element,
    mux: Gst.Element,
    audio_pad: Gst.Pad | None,
) -> None:
    for element in elements:
        try:
            element.set_state(Gst.State.NULL)
        except Exception:  # noqa: BLE001
            pass
    if audio_pad is not None:
        try:
            queue.get_static_pad("src").unlink(audio_pad)
        except Exception:  # noqa: BLE001
            pass
        try:
            mux.release_request_pad(audio_pad)
        except Exception:  # noqa: BLE001
            pass
    for element in elements:
        try:
            pipeline.remove(element)
        except Exception:  # noqa: BLE001
            pass
