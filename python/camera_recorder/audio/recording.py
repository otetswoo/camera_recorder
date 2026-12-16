"""Аудиоветка GStreamer для записи AAC."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from .devices import AudioDevice

log = logging.getLogger(__name__)


def db_to_amplitude(db: float) -> float:
    """dBFS → 0..1 с отсечкой низкого уровня."""
    if db <= -60.0:
        return 0.0
    return max(0.0, min(1.0, 10.0 ** (db / 20.0)))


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
    raise RuntimeError(f"Не найден {codec.upper()}-кодировщик или парсер GStreamer")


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
            f"Не найден GStreamer-элемент {factory} для аудиоисточника {device.api}; "
            "установите gst-plugins-base1.0 (ALT) или gstreamer1.0-plugins-base (Debian/Ubuntu)"
        )
    if device.device:
        if source.find_property("device") is None:
            raise RuntimeError(f"Источник {factory} не поддерживает выбор устройства")
        source.set_property("device", device.device)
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
            "Не хватает элементов аудиоветки GStreamer: " + ", ".join(missing)
        )

    filter_.set_property("caps", Gst.Caps.from_string("audio/x-raw,rate=48000,channels=2"))
    volume.set_property("volume", max(0, min(200, gain_percent)) / 100.0)
    level.set_property("interval", 100_000_000)
    level.set_property("post-messages", True)
    queue.set_property("max-size-buffers", 4)
    queue.set_property("max-size-bytes", 0)
    queue.set_property("max-size-time", 0)

    elements = [source, convert, resample, filter_, volume, level, encoder, parser, queue]
    for element in elements:
        if not pipeline.add(element):
            raise RuntimeError(f"не удалось добавить {element.get_name()}")
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            raise RuntimeError(f"не удалось связать {left.get_name()} → {right.get_name()}")

    audio_pad = None
    try:
        audio_pad = mux.request_pad_simple("audio_%u")
    except Exception:
        audio_pad = None
    if audio_pad is not None:
        if queue.get_static_pad("src").link(audio_pad) != Gst.PadLinkReturn.OK:
            raise RuntimeError(f"не удалось подключить звук {codec} к {mux.get_factory().get_name()}")
    elif not queue.link(mux):
        raise RuntimeError(f"не удалось подключить звук {codec} к {mux.get_factory().get_name()}")

    for element in elements:
        element.sync_state_with_parent()
    return AudioBranch(elements=elements, queue=queue, level=level, parser=parser)
