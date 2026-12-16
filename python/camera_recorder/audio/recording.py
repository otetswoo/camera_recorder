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


def _make_aac_encoder() -> Gst.Element:
    for factory, prop, value in (
        ("avenc_aac", "bitrate", 128_000),
        ("voaacenc", "bitrate", 128_000),
        ("faac", "bitrate", 128_000),
    ):
        element = Gst.ElementFactory.make(factory, "audio-encoder")
        if element is not None:
            try:
                element.set_property(prop, value)
            except (TypeError, ValueError):
                pass
            return element
    raise RuntimeError("Не найден AAC-кодировщик (avenc_aac/voaacenc/faac)")


def build_audio_branch(
    pipeline: Gst.Pipeline,
    device: AudioDevice,
    gain_percent: int,
    mux: Gst.Element,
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
    encoder = _make_aac_encoder()
    parser = Gst.ElementFactory.make("aacparse", "audio-parser")
    queue = Gst.ElementFactory.make("queue", "audio-queue")
    named_elements = (
        ("audioconvert", convert),
        ("audioresample", resample),
        ("capsfilter", filter_),
        ("volume", volume),
        ("level", level),
        ("aacparse", parser),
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
            raise RuntimeError("не удалось подключить звук к mp4mux")
    elif not queue.link(mux):
        raise RuntimeError("не удалось подключить звук к mp4mux")

    for element in elements:
        element.sync_state_with_parent()
    return AudioBranch(elements=elements, queue=queue, level=level, parser=parser)
