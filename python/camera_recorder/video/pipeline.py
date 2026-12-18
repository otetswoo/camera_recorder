"""Общие помощники GStreamer."""

from __future__ import annotations
from ..i18n import _

import logging
import re
from dataclasses import dataclass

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
        raise PipelineError(_('Не найден элемент GStreamer «{}»').format(factory))
    for key, value in properties.items():
        element.set_property(key.replace("_", "-"), value)
    return element


def caps(text: str) -> Gst.Caps:
    ensure_gst()
    result = Gst.Caps.from_string(text)
    if result is None:
        raise PipelineError(_('Некорректные caps: {}').format(text))
    return result


def link_many(elements: list[Gst.Element]) -> None:
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(left.get_name(), right.get_name())
            )


def link_pads(source: Gst.Pad, sink: Gst.Pad) -> None:
    result = source.link(sink)
    if result != Gst.PadLinkReturn.OK:
        raise PipelineError(_('Не удалось связать площадки: {}').format(result))


def add_all(pipeline: Gst.Pipeline, elements: list[Gst.Element]) -> None:
    for element in elements:
        if not pipeline.add(element):
            raise PipelineError(_('Не удалось добавить {} в pipeline').format(element.get_name()))


GST_FORMATS = {
    "YUYV": "YUY2",
    "YUY2": "YUY2",
    "UYVY": "UYVY",
    "NV12": "NV12",
    "NV21": "NV21",
    "YU12": "I420",
    "I420": "I420",
    "YV12": "YV12",
    "RGB3": "RGB",
    "BGR3": "BGR",
    "GREY": "GRAY8",
    "Y8": "GRAY8",
}

V4L2_FORMATS = {
    "YUY2": "YUYV",
    "UYVY": "UYVY",
    "NV12": "NV12",
    "NV21": "NV21",
    "I420": "YU12",
    "YV12": "YV12",
    "RGB": "RGB3",
    "BGR": "BGR3",
    "GRAY8": "GREY",
}


@dataclass(frozen=True)
class ActualMode:
    width: int
    height: int
    fps: float
    format: str


def capture_caps_string(
    width: int,
    height: int,
    fps: int,
    format: str = "",
    mjpeg: bool = False,
) -> str:
    code = (format or "").strip().upper() or ("MJPG" if mjpeg else "YUYV")
    if code in ("JPEG", "MJPG"):
        base = "image/jpeg"
    else:
        gst_format = GST_FORMATS.get(code)
        base = "video/x-raw" + (f",format={gst_format}" if gst_format else "")
    return f"{base},width={width},height={height},framerate={max(1, fps)}/1"


def parse_negotiated_caps(caps: Gst.Caps | None) -> ActualMode | None:
    if caps is None or caps.get_size() == 0:
        return None
    structure = caps.get_structure(0)
    name = structure.get_name()
    if name not in ("video/x-raw", "image/jpeg"):
        return None
    text = structure.to_string()
    width_match = re.search(r"width=\(int\)(\d+)", text)
    height_match = re.search(r"height=\(int\)(\d+)", text)
    if not width_match or not height_match:
        return None
    width, height = int(width_match.group(1)), int(height_match.group(1))
    fps = 0.0
    rate_match = re.search(r"framerate=\(fraction\)(\d+)/(\d+)", text)
    if rate_match and int(rate_match.group(2)):
        fps = float(rate_match.group(1)) / float(rate_match.group(2))
    if name == "image/jpeg":
        code = "MJPG"
    else:
        fmt_match = re.search(r"format=\(string\)([A-Za-z0-9_]+)", text)
        raw = fmt_match.group(1) if fmt_match else ""
        if raw.upper() == "DMA_DRM":
            drm_match = re.search(r"drm-format=\(string\)([A-Za-z0-9_]+)", text)
            raw = drm_match.group(1) if drm_match else ""
        code = V4L2_FORMATS.get(raw.upper(), raw.upper() or "YUYV")
    return ActualMode(width, height, fps, code)

def actual_matches_plan(actual: ActualMode | None, plan) -> bool:
    if actual is None:
        return False
    if actual.width != plan.width or actual.height != plan.height:
        return False
    if actual.fps and abs(actual.fps - float(plan.capture_fps)) > 0.6:
        return False
    requested = (plan.format or ("MJPG" if plan.mjpeg else "YUYV")).upper()
    if requested in ("JPEG", "MJPEG"):
        requested = "MJPG"
    if actual.format.upper() != requested:
        # Камера могла вернуть эквивалентный несжатый fourcc.
        if not (actual.format.upper() == "YUYV" and requested in ("YUY2", "YUYV")):
            return False
    return True
