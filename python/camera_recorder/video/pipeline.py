"""Общие помощники GStreamer."""

from __future__ import annotations

import logging

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

log = logging.getLogger(__name__)

_gst_ready = False


class PipelineError(RuntimeError):
    pass


def ensure_gst() -> None:
    global _gst_ready
    if not _gst_ready:
        Gst.init(None)
        _gst_ready = True


def make(factory: str, name: str | None = None, **properties) -> Gst.Element:
    ensure_gst()
    element = Gst.ElementFactory.make(factory, name)
    if element is None:
        raise PipelineError(f"Не найден элемент GStreamer «{factory}»")
    for key, value in properties.items():
        element.set_property(key.replace("_", "-"), value)
    return element


def caps(text: str) -> Gst.Caps:
    ensure_gst()
    result = Gst.Caps.from_string(text)
    if result is None:
        raise PipelineError(f"Некорректные caps: {text}")
    return result


def link_many(elements: list[Gst.Element]) -> None:
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            raise PipelineError(
                f"Не удалось связать {left.get_name()} и {right.get_name()}"
            )


def link_pads(source: Gst.Pad, sink: Gst.Pad) -> None:
    result = source.link(sink)
    if result != Gst.PadLinkReturn.OK:
        raise PipelineError(f"Не удалось связать площадки: {result}")


def add_all(pipeline: Gst.Pipeline, elements: list[Gst.Element]) -> None:
    for element in elements:
        if not pipeline.add(element):
            raise PipelineError(f"Не удалось добавить {element.get_name()} в pipeline")
