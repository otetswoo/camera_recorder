"""Обнаружение видеокодировщиков, контейнеров и проверка их работоспособности."""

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
CODEC_VP9 = "vp9"
CODEC_AV1 = "av1"

PARSERS = {
    CODEC_HEVC: "h265parse",
    CODEC_H264: "h264parse",
    CODEC_VP9: "vp9parse",
    CODEC_AV1: "av1parse",
}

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
    ("vp9enc", "VP9", CODEC_VP9, False),
    ("v4l2vp9enc", "V4L2 VP9", CODEC_VP9, True),
    ("vaapivp9enc", "VA-API VP9", CODEC_VP9, True),
    ("aomenc", "AV1 (aomenc)", CODEC_AV1, False),
    ("svtav1enc", "AV1 (SVT-AV1)", CODEC_AV1, False),
    ("rav1enc", "AV1 (rav1e)", CODEC_AV1, False),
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
        codec = {
            CODEC_HEVC: "H.265 (HEVC)",
            CODEC_H264: "H.264",
            CODEC_VP9: "VP9",
            CODEC_AV1: "AV1",
        }.get(self.codec, self.codec)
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


@dataclass(frozen=True)
class ContainerSpec:
    key: str
    title: str
    muxer: str
    extension: str
    video_codecs: tuple[str, ...]
    audio_codecs: tuple[str, ...]


CONTAINERS: dict[str, ContainerSpec] = {
    "mp4": ContainerSpec("mp4", "MP4", "mp4mux", "mp4", (CODEC_H264, CODEC_HEVC), ("aac",)),
    "mkv": ContainerSpec(
        "mkv", "MKV", "matroskamux", "mkv", (CODEC_H264, CODEC_HEVC, CODEC_VP9, CODEC_AV1), ("aac", "opus")
    ),
    "webm": ContainerSpec(
        "webm", "WebM", "webmmux", "webm", (CODEC_VP9, CODEC_AV1), ("opus",)
    ),
}

AUDIO_ENCODERS: dict[str, tuple[tuple[str, str, str, float], ...]] = {
    "aac": (
        ("avenc_aac", "AAC (libav)", "aacparse", 1.0),
        ("voaacenc", "AAC", "aacparse", 1.0),
        ("faac", "AAC (FAAC)", "aacparse", 1.0),
    ),
    "opus": (
        ("opusenc", "Opus", "opusparse", 1.0),
        ("avenc_opus", "Opus (libav)", "opusparse", 1.0),
    ),
}


def _registry_names() -> set[str]:
    ensure_gst()
    registry = Gst.Registry.get()
    names: set[str] = set()
    for factory in registry.get_feature_list(Gst.ElementFactory):
        name = factory.get_name()
        if not name.endswith("enc"):
            continue
        if any(part in name for part in ("parse", "pay", "demux", "mux")):
            continue
        if any(token in name for token in ("264", "265", "hevc", "vp9", "av1")):
            names.add(name)
    return names


def _extra_candidates() -> list[tuple[str, str, str, bool]]:
    known = {item[0] for item in PREFERRED}
    result: list[tuple[str, str, str, bool]] = []
    for name in sorted(_registry_names() - known):
        if "265" in name or "hevc" in name:
            codec = CODEC_HEVC
        elif "264" in name:
            codec = CODEC_H264
        elif "vp9" in name:
            codec = CODEC_VP9
        elif "av1" in name:
            codec = CODEC_AV1
        else:
            continue
        hardware = name.startswith(_HARDWARE_PREFIXES)
        title = name
        try:
            factory = Gst.ElementFactory.find(name)
            if factory is not None:
                title = factory.get_metadata("long-name") or name
        except Exception:  # noqa: BLE001
            pass
        result.append((name, title, codec, hardware))
    return result


def detect() -> list[EncoderInfo]:
    ensure_gst()
    candidates = list(PREFERRED) + _extra_candidates()
    result: list[EncoderInfo] = []
    seen: set[str] = set()
    for factory, title, codec, hardware in candidates:
        if factory in seen:
            continue
        seen.add(factory)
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
        make("videotestsrc", num_buffers=10, is_live=False),
        make("capsfilter", caps=Gst.Caps.from_string("video/x-raw,width=320,height=180,framerate=10/1")),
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
            encoder.set_property("bitrate", 400)
        except (TypeError, ValueError):
            pass
    elif encoder.find_property("target-bitrate") is not None:
        try:
            encoder.set_property("target-bitrate", 1_500_000)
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


def _usable(info: EncoderInfo) -> bool:
    return info.available and not info.error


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


def resolve_codec(requested: str, profile: str) -> str:
    key = (requested or "auto").strip().lower()
    if key != "auto":
        if key not in PARSERS:
            raise PipelineError(f"Неизвестный видеокодек: {requested}")
        return key
    if profile == "high" and any(item.codec == CODEC_HEVC and item.available for item in detect()):
        return CODEC_HEVC
    return CODEC_H264


def select_codec(codec: str, preference: str = "auto") -> EncoderInfo:
    """Выбирает работоспособный кодировщик указанного кодека."""
    if codec not in PARSERS:
        raise PipelineError(f"Неизвестный видеокодек: {codec}")
    with _CACHE_LOCK:
        infos = list(_CACHE) if _CACHE is not None else detect()
    if preference and preference != "auto":
        info = next((item for item in detect() if item.factory == preference), None)
        if info is None:
            raise PipelineError(f"Кодировщик «{preference}» не установлен")
        if info.codec != codec:
            raise PipelineError(
                f"Кодировщик {info.factory} кодирует {info.codec}, а выбран кодек {codec}"
            )
        if not info.available:
            raise PipelineError(f"Кодировщик «{preference}» недоступен: нет элемента или парсера")
        if info.error:
            raise PipelineError(f"Кодировщик «{preference}» не прошёл проверку: {info.error}")
        if not info.verified:
            probe(info.factory, info.codec)
            info = replace(info, verified=True)
        return info

    candidates = [
        item for item in infos if item.codec == codec and _usable(item)
    ]
    candidates.sort(key=lambda item: (not item.verified, not item.hardware))
    for info in candidates:
        if info.verified:
            return info
        try:
            probe(info.factory, info.codec)
            return replace(info, verified=True, error=None)
        except Exception as error:  # noqa: BLE001
            log.warning("кодировщик %s не прошёл проверку: %s", info.factory, error)
    raise PipelineError(
        f"Нет работоспособного кодировщика для {codec}. Установите соответствующий плагин GStreamer."
    )


def select(preference: str | None) -> EncoderInfo:
    if not preference or preference == "auto":
        return select_auto()
    info = next((item for item in detect() if item.factory == preference), None)
    if info is None:
        raise PipelineError(f"Кодировщик «{preference}» не установлен")
    return select_codec(info.codec, preference)


def clamp_bitrate(factory: str, requested: int) -> int:
    ensure_gst()
    element = Gst.ElementFactory.make(factory, None)
    if element is None:
        raise PipelineError(f"Кодировщик {factory} недоступен")
    spec = element.find_property("bitrate")
    if spec is None:
        spec = element.find_property("target-bitrate")
    if spec is None:
        return int(requested)
    minimum = getattr(spec, "minimum", 1)
    maximum = getattr(spec, "maximum", 2_000_000)
    return int(max(minimum, min(maximum, int(requested))))


def set_encoder_bitrate(element: Gst.Element, kbps: int) -> int:
    """Устанавливает битрейт с учётом единиц свойств разных кодировщиков (кбит/с или бит/с)."""
    requested = max(1, int(kbps))
    if element.find_property("bitrate") is not None:
        element.set_property("bitrate", requested)
        return requested
    if element.find_property("target-bitrate") is not None:
        # vp9enc ожидает бит/с; для target-bitrate>100000 считаем единицы бит/с.
        element.set_property("target-bitrate", requested * 1000)
        return requested
    raise PipelineError(f"Кодировщик {element.get_name()} не поддерживает битрейт")


def container_spec(key: str) -> ContainerSpec:
    return CONTAINERS.get((key or "mp4").strip().lower(), CONTAINERS["mp4"])


def container_available(key: str) -> bool:
    ensure_gst()
    spec = container_spec(key)
    return Gst.ElementFactory.find(spec.muxer) is not None


def compatible_container(codec: str, requested: str) -> ContainerSpec:
    key = (requested or "mp4").strip().lower()
    spec = CONTAINERS.get(key)
    if spec is not None and codec in spec.video_codecs and container_available(key):
        return spec
    # Подбираем ближайший контейнер, совместимый с кодеком.
    for fallback in ("mp4", "mkv", "webm"):
        candidate = CONTAINERS[fallback]
        if codec in candidate.video_codecs and container_available(fallback):
            return candidate
    raise PipelineError(f"Нет доступного контейнера GStreamer для кодека {codec}")


def audio_encoder_available(codec: str) -> bool:
    ensure_gst()
    entries = AUDIO_ENCODERS.get(codec, ())
    for factory, _title, parser, _scale in entries:
        if Gst.ElementFactory.find(factory) is not None and Gst.ElementFactory.find(parser) is not None:
            return True
    return False


def audio_codec_for_container(container: str, requested: str) -> str:
    spec = container_spec(container)
    key = (requested or "aac").strip().lower()
    if key in spec.audio_codecs and audio_encoder_available(key):
        return key
    for fallback in spec.audio_codecs:
        if audio_encoder_available(fallback):
            return fallback
    raise PipelineError(f"Нет доступного аудиокодека для контейнера {spec.title}")
