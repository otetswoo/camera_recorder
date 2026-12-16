"""Обнаружение видеокодировщиков и проверка их реальной работоспособности."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, replace

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from .pipeline import PipelineError, ensure_gst, make

log = logging.getLogger(__name__)

CODEC_HEVC = "hevc"
CODEC_H264 = "h264"

PARSERS = {CODEC_HEVC: "h265parse", CODEC_H264: "h264parse"}

PREFERRED: tuple[tuple[str, str, str, bool], ...] = (
    ("vah265enc", "VA-API HEVC", CODEC_HEVC, True),
    ("nvh265enc", "NVIDIA NVENC HEVC", CODEC_HEVC, True),
    ("v4l2h265enc", "V4L2 HEVC", CODEC_HEVC, True),
    ("msdkh265enc", "Intel Media SDK HEVC", CODEC_HEVC, True),
    ("x265enc", "x265", CODEC_HEVC, False),
    ("vah264enc", "VA-API H.264", CODEC_H264, True),
    ("nvh264enc", "NVIDIA NVENC H.264", CODEC_H264, True),
    ("v4l2h264enc", "V4L2 H.264", CODEC_H264, True),
    ("x264enc", "x264", CODEC_H264, False),
    ("openh264enc", "OpenH264", CODEC_H264, False),
)

_HARDWARE_PREFIXES = ("vah", "vaapi", "nv", "v4l2", "msdk", "qsv", "amf", "omx", "d3d")
_CACHE: list["EncoderInfo"] | None = None
_CACHE_LOCK = threading.Lock()


@dataclass(frozen=True)
class EncoderInfo:
    factory: str
    title: str
    codec: str
    hardware: bool
    available: bool = False
    verified: bool = False
    error: str | None = None

    @property
    def label(self) -> str:
        codec = "H.265 (HEVC)" if self.codec == CODEC_HEVC else "H.264"
        kind = "аппаратный" if self.hardware else "программный"
        return f"{self.title} ({codec}, {kind})"

    @property
    def status_label(self) -> str:
        if not self.available:
            return f"{self.label} — не установлен"
        if self.error:
            return f"{self.label} — не работает: {self.error}"
        if self.verified:
            return f"{self.label} — проверен"
        return f"{self.label} — не проверен"

    @property
    def parser(self) -> str:
        return PARSERS[self.codec]


def _registry_names() -> set[str]:
    ensure_gst()
    registry = Gst.Registry.get()
    names: set[str] = set()
    for factory in registry.get_feature_list(Gst.ElementFactory):
        name = factory.get_name()
        if name.endswith("enc") and ("264" in name or "265" in name or "hevc" in name):
            if not any(part in name for part in ("parse", "pay", "demux", "mux")):
                names.add(name)
    return names


def _extra_candidates() -> list[tuple[str, str, str, bool]]:
    known = {item[0] for item in PREFERRED}
    result: list[tuple[str, str, str, bool]] = []
    for name in sorted(_registry_names() - known):
        codec = CODEC_HEVC if ("265" in name or "hevc" in name) else CODEC_H264
        hardware = name.startswith(_HARDWARE_PREFIXES)
        title = name
        try:
            factory = Gst.ElementFactory.find(name)
            if factory is not None:
                title = factory.get_metadata("long-name") or name
        except Exception:
            pass
        result.append((name, title, codec, hardware))
    return result


def detect() -> list[EncoderInfo]:
    ensure_gst()
    candidates = list(PREFERRED) + _extra_candidates()
    result: list[EncoderInfo] = []
    for factory, title, codec, hardware in candidates:
        available = (
            Gst.ElementFactory.find(factory) is not None
            and Gst.ElementFactory.find(PARSERS[codec]) is not None
        )
        result.append(
            EncoderInfo(
                factory=factory,
                title=title,
                codec=codec,
                hardware=hardware,
                available=available,
            )
        )
    return result


def probe(factory: str, codec: str, timeout: float = 5.0) -> None:
    ensure_gst()
    parser_name = PARSERS.get(codec)
    if not parser_name:
        raise PipelineError(f"Неизвестный кодек: {codec}")
    pipeline = Gst.Pipeline.new(f"probe-{factory}")
    elements = [
        make("videotestsrc", num_buffers=20, is_live=False),
        make("capsfilter", caps=Gst.Caps.from_string("video/x-raw,width=640,height=480,framerate=15/1")),
        make("videoconvert"),
        make(factory),
        make(parser_name),
        make("fakesink", sync=False),
    ]
    for element in elements:
        if not pipeline.add(element):
            raise PipelineError(f"Не удалось добавить {element.get_name()}")
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            raise PipelineError(f"Не удалось связать {left.get_name()} → {right.get_name()}")

    encoder = elements[3]
    if encoder.find_property("bitrate") is not None:
        try:
            encoder.set_property("bitrate", 500)
        except (TypeError, ValueError):
            pass

    state = pipeline.set_state(Gst.State.PLAYING)
    if state == Gst.StateChangeReturn.FAILURE:
        pipeline.set_state(Gst.State.NULL)
        raise PipelineError("pipeline не запустился")

    bus = pipeline.get_bus()
    deadline = time.monotonic() + timeout
    result: str | None = "тайм-аут проверки"
    try:
        while time.monotonic() < deadline:
            remaining = max(1, int((deadline - time.monotonic()) * Gst.SECOND))
            message = bus.timed_pop_filtered(remaining, Gst.MessageType.EOS | Gst.MessageType.ERROR)
            if message is None:
                continue
            if message.type == Gst.MessageType.EOS:
                result = None
                break
            if message.type == Gst.MessageType.ERROR:
                error, debug = message.parse_error()
                result = f"{error.message} ({debug or ''})".strip()
                break
    finally:
        pipeline.set_state(Gst.State.NULL)
    if result:
        raise PipelineError(result)


def verify_all() -> list[EncoderInfo]:
    global _CACHE
    result: list[EncoderInfo] = []
    for info in detect():
        if not info.available:
            result.append(info)
            continue
        try:
            probe(info.factory, info.codec)
            result.append(replace(info, verified=True, error=None))
        except Exception as error:  # noqa: BLE001 - причина показывается пользователю
            log.warning("кодировщик %s не прошёл проверку: %s", info.factory, error)
            result.append(replace(info, verified=False, error=str(error)))
    with _CACHE_LOCK:
        _CACHE = result
    return result


def verified_list() -> list[EncoderInfo]:
    with _CACHE_LOCK:
        cached = _CACHE
    return list(cached) if cached is not None else detect()


def invalidate() -> None:
    global _CACHE
    with _CACHE_LOCK:
        _CACHE = None


def select_auto() -> EncoderInfo:
    with _CACHE_LOCK:
        cached = _CACHE
    if cached is None:
        cached = verify_all()
    for info in cached:
        if info.available and info.verified:
            return info
    raise PipelineError(
        "Не найдено работоспособного кодировщика H.265/H.264. "
        "Установите плагины GStreamer (x265enc или x264enc)."
    )


def select(preference: str | None) -> EncoderInfo:
    if not preference or preference == "auto":
        return select_auto()
    with _CACHE_LOCK:
        cached = list(_CACHE) if _CACHE is not None else detect()
    info = next((item for item in cached if item.factory == preference), None)
    if info is None:
        info = next((item for item in detect() if item.factory == preference), None)
    if info is None:
        raise PipelineError(f"Кодировщик «{preference}» не установлен")
    if not info.available:
        raise PipelineError(f"Кодировщик «{preference}» недоступен: нет элемента или парсера")
    if info.error:
        raise PipelineError(f"Кодировщик «{preference}» не прошёл проверку: {info.error}")
    if not info.verified:
        probe(info.factory, info.codec)
        info = replace(info, verified=True)
    return info


def clamp_bitrate(factory: str, requested: int) -> int:
    ensure_gst()
    element = Gst.ElementFactory.make(factory, None)
    if element is None:
        raise PipelineError(f"Кодировщик {factory} недоступен")
    spec = element.find_property("bitrate")
    if spec is None:
        raise PipelineError(f"Кодировщик {factory} не поддерживает битрейт")
    minimum = getattr(spec, "minimum", 1)
    maximum = getattr(spec, "maximum", 2_000_000)
    return int(max(minimum, min(maximum, requested)))
