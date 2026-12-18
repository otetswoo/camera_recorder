"""Проверка совместимости контейнеров и кодеков по фактическим плагинам GStreamer.

Модуль работает только с реестром и pad-шаблонами GStreamer: pipeline не
создаётся и не запускается, поэтому проверки можно вызывать из UI-потока.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from .encoders import (  # noqa: E402
    AUDIO_ENCODERS,
    CONTAINERS,
    CODEC_AV1,
    CODEC_H264,
    CODEC_HEVC,
    CODEC_VP9,
    PARSERS,
    PREFERRED,
    ContainerSpec,
)
from .pipeline import ensure_gst  # noqa: E402

VIDEO_LABELS = {
    CODEC_H264: "H.264",
    CODEC_HEVC: "H.265 (HEVC)",
    CODEC_VP9: "VP9",
    CODEC_AV1: "AV1",
}
AUDIO_LABELS = {
    "aac": "AAC",
    "opus": "Opus",
}
CONTAINER_ORDER = tuple(CONTAINERS)
VIDEO_CODEC_ORDER = (CODEC_H264, CODEC_HEVC, CODEC_VP9, CODEC_AV1)
AUDIO_CODEC_ORDER = ("aac", "opus")

_CACHE_LOCK = threading.RLock()
_CACHE: dict[tuple, object] = {}
_INVENTORY_FACTORY = None
_INVENTORY = None


@dataclass(frozen=True)
class CompatibilityIssue:
    code: str
    message: str
    element: str | None = None


@dataclass(frozen=True)
class CompatibilityResult:
    ok: bool
    container: str | None = None
    container_spec: ContainerSpec | None = None
    video_codec: str | None = None
    video_encoder: str | None = None
    audio_codec: str | None = None
    audio_encoder: str | None = None
    issues: tuple[CompatibilityIssue, ...] = ()
    adjustments: tuple[str, ...] = ()
    requested_container: str | None = None
    requested_video_codec: str | None = None
    requested_audio_codec: str | None = None

    @property
    def reason(self) -> str:
        return "; ".join(issue.message for issue in self.issues)

    @property
    def warning(self) -> str:
        return "; ".join(self.adjustments)

    @property
    def adjusted(self) -> bool:
        return bool(self.adjustments)


@dataclass(frozen=True)
class _Support:
    ok: bool
    issues: tuple[CompatibilityIssue, ...] = ()
    encoders: tuple[str, ...] = ()


def _issue(code: str, message: str, element: str | None = None) -> CompatibilityIssue:
    return CompatibilityIssue(code=code, message=message, element=element)


def _label(labels: dict[str, str], key: str) -> str:
    return labels.get(key, key)


def _normalize(value: str | None) -> str:
    return (value or "").strip().lower()


def _is_wildcard_caps(caps: Gst.Caps | None) -> bool:
    if caps is None:
        return False
    try:
        if caps.is_any():
            return True
        if caps.is_empty():
            return False
        size = caps.get_size()
        if size <= 0:
            return False
        return all(
            caps.get_structure(index).get_name() == "unknown/unknown"
            for index in range(size)
        )
    except Exception:  # noqa: BLE001 - повреждённые/пустые caps считаем неподходящими
        return False


def _caps_intersect(left: Gst.Caps | None, right: Gst.Caps | None) -> bool:
    if left is None or right is None:
        return False
    if _is_wildcard_caps(left) or _is_wildcard_caps(right):
        return True
    try:
        if left.is_empty() or right.is_empty():
            return False
        return bool(left.can_intersect(right))
    except Exception:  # noqa: BLE001
        return False


def _merge_template_caps(templates) -> Gst.Caps | None:
    merged = Gst.Caps.new_empty()
    found = False
    for template in templates:
        caps = template.get_caps()
        if caps is None or caps.is_empty():
            continue
        merged.append(caps)
        found = True
    return merged if found else None


def _select_mux_sink_caps(templates, kind: str) -> Gst.Caps | None:
    """Выбирает caps sink-шаблонов муксера для видео или аудио.

    Учитывает request-шаблоны с именами ``video_%u``/``audio_%u`` и, если имя
    шаблона нейтральное, ориентируется на медиатип внутри caps.
    """
    sinks = [
        template
        for template in templates
        if getattr(template, "direction", None) == Gst.PadDirection.SINK
    ]
    named = [
        template
        for template in sinks
        if str(getattr(template, "name_template", "") or "").startswith(kind)
    ]
    if named:
        return _merge_template_caps(named)

    matched = []
    prefix = f"{kind}/"
    for template in sinks:
        caps = template.get_caps()
        if caps is None or caps.is_empty():
            continue
        try:
            size = caps.get_size()
        except Exception:  # noqa: BLE001
            continue
        for index in range(size):
            if caps.get_structure(index).get_name().startswith(prefix):
                matched.append(template)
                break
    return _merge_template_caps(matched) if matched else None


class _SystemInventory:
    """Доступ к фабрикам и pad-шаблонам реального реестра GStreamer."""

    def __init__(self) -> None:
        ensure_gst()
        self._templates: dict[str, tuple] = {}
        self._names: set[str] | None = None

    def has_factory(self, name: str) -> bool:
        return bool(name) and Gst.ElementFactory.find(name) is not None

    def factory_names(self) -> set[str]:
        if self._names is None:
            registry = Gst.Registry.get()
            self._names = {
                factory.get_name()
                for factory in registry.get_feature_list(Gst.ElementFactory)
            }
        return set(self._names)

    def _pad_templates(self, name: str) -> tuple:
        if name not in self._templates:
            factory = Gst.ElementFactory.find(name)
            if factory is None:
                self._templates[name] = ()
            else:
                try:
                    self._templates[name] = tuple(factory.get_static_pad_templates())
                except Exception:  # noqa: BLE001
                    self._templates[name] = ()
        return self._templates[name]

    def src_caps(self, name: str) -> Gst.Caps | None:
        templates = [
            template
            for template in self._pad_templates(name)
            if template.direction == Gst.PadDirection.SRC
        ]
        return _merge_template_caps(templates) if templates else None

    def sink_caps(self, name: str) -> Gst.Caps | None:
        templates = [
            template
            for template in self._pad_templates(name)
            if template.direction == Gst.PadDirection.SINK
        ]
        return _merge_template_caps(templates) if templates else None

    def mux_sink_caps(self, name: str, kind: str) -> Gst.Caps | None:
        templates = self._pad_templates(name)
        return _select_mux_sink_caps(templates, kind) if templates else None


def _get_inventory():
    global _INVENTORY
    if _INVENTORY is None:
        factory = _INVENTORY_FACTORY or _SystemInventory
        _INVENTORY = factory()
    return _INVENTORY


def clear_cache() -> None:
    """Сбрасывает кэш проверок и снимок реестра GStreamer."""
    global _INVENTORY
    with _CACHE_LOCK:
        _INVENTORY = None
        _CACHE.clear()


invalidate_cache = clear_cache


def _cached(key: tuple, compute):
    with _CACHE_LOCK:
        if key in _CACHE:
            return _CACHE[key]
        value = compute()
        _CACHE[key] = value
        return value


def _safe_has_factory(inventory, name: str) -> bool:
    try:
        return bool(inventory.has_factory(name))
    except Exception:  # noqa: BLE001
        return False


def _guess_video_codec(factory: str) -> str | None:
    if "265" in factory or "hevc" in factory:
        return CODEC_HEVC
    if "264" in factory:
        return CODEC_H264
    if "vp9" in factory:
        return CODEC_VP9
    if "av1" in factory:
        return CODEC_AV1
    return None


def _codec_for_factory(factory: str) -> str | None:
    for known, _title, codec, _hardware in PREFERRED:
        if known == factory:
            return codec
    return _guess_video_codec(factory)


def _video_encoder_names(inventory, codec: str) -> tuple[str, ...]:
    result: list[str] = []
    for factory, _title, candidate_codec, _hardware in PREFERRED:
        if candidate_codec == codec and factory not in result:
            result.append(factory)
    known = {item[0] for item in PREFERRED}
    try:
        names = set(inventory.factory_names())
    except Exception:  # noqa: BLE001
        names = set()
    for name in sorted(names - known):
        if not name.endswith("enc"):
            continue
        if any(part in name for part in ("parse", "pay", "demux", "mux")):
            continue
        if _guess_video_codec(name) == codec:
            result.append(name)
    return tuple(result)


def _video_chain_ok(inventory, factory: str, parser: str, muxer: str) -> tuple[bool, str | None]:
    encoder_caps = inventory.src_caps(factory)
    if encoder_caps is None:
        return False, "не удалось определить caps видеокодировщика"
    parser_sink = inventory.sink_caps(parser)
    if parser_sink is None:
        return False, f"у парсера {parser} нет входных caps"
    if not _caps_intersect(encoder_caps, parser_sink):
        return False, f"caps кодировщика не подходят к парсеру {parser}"
    parser_src = inventory.src_caps(parser)
    if parser_src is None:
        return False, f"у парсера {parser} нет выходных caps"
    mux_caps = inventory.mux_sink_caps(muxer, "video")
    if mux_caps is None:
        return False, f"у мультиплексора {muxer} нет видеовхода"
    if not _caps_intersect(parser_src, mux_caps):
        return False, f"caps парсера {parser} не пересекаются с видеовходом {muxer}"
    return True, None


def _video_support(container_key: str, codec: str) -> _Support:
    def compute() -> _Support:
        inventory = _get_inventory()
        spec = CONTAINERS.get(container_key)
        if spec is None:
            return _Support(
                False,
                (_issue("unknown_container", f"Неизвестный контейнер: «{container_key}»."),),
            )
        if codec not in PARSERS:
            return _Support(
                False,
                (
                    _issue(
                        "unknown_video_codec",
                        f"Неизвестный видеокодек: «{codec}». "
                        f"Доступны: {', '.join(_label(VIDEO_LABELS, item) for item in VIDEO_CODEC_ORDER)}.",
                    ),
                ),
            )
        if codec not in spec.video_codecs:
            allowed = ", ".join(_label(VIDEO_LABELS, item) for item in spec.video_codecs)
            return _Support(
                False,
                (
                    _issue(
                        "unsupported_video",
                        f"Контейнер {spec.title} не поддерживает видеокодек "
                        f"{_label(VIDEO_LABELS, codec)}. Поддерживаемые: {allowed}.",
                        element=spec.muxer,
                    ),
                ),
            )
        muxer = spec.muxer
        if not _safe_has_factory(inventory, muxer):
            return _Support(
                False,
                (
                    _issue(
                        "missing_muxer",
                        f"Не установлен мультиплексор GStreamer {muxer} для контейнера "
                        f"{spec.title}. Установите плагин GStreamer, содержащий {muxer}.",
                        element=muxer,
                    ),
                ),
            )
        parser = PARSERS[codec]
        if not _safe_has_factory(inventory, parser):
            return _Support(
                False,
                (
                    _issue(
                        "missing_parser",
                        f"Не установлен парсер GStreamer {parser} для видеокодека "
                        f"{_label(VIDEO_LABELS, codec)}. Установите плагин GStreamer, "
                        f"содержащий {parser}.",
                        element=parser,
                    ),
                ),
            )

        candidates = _video_encoder_names(inventory, codec)
        installed = [name for name in candidates if _safe_has_factory(inventory, name)]
        if not installed:
            expected = ", ".join(candidates) or "видеокодировщик"
            return _Support(
                False,
                (
                    _issue(
                        "missing_video_encoder",
                        f"Не установлен видеокодировщик для {_label(VIDEO_LABELS, codec)}. "
                        f"Установите плагин GStreamer с одним из элементов: {expected}.",
                    ),
                ),
            )

        working: list[str] = []
        failures: list[tuple[str, str]] = []
        for factory in installed:
            ok, detail = _video_chain_ok(inventory, factory, parser, muxer)
            if ok:
                working.append(factory)
            else:
                failures.append((factory, detail or "caps несовместимы"))
        if not working:
            factory, detail = failures[0]
            return _Support(
                False,
                (
                    _issue(
                        "incompatible_video",
                        f"Видеокодировщик {factory} несовместим с контейнером "
                        f"{spec.title} ({muxer}): {detail}.",
                        element=factory,
                    ),
                ),
            )
        return _Support(True, (), tuple(working))

    return _cached(("video", container_key, codec), compute)


def _audio_chain_ok(inventory, factory: str, parser: str, muxer: str) -> tuple[bool, str | None]:
    encoder_caps = inventory.src_caps(factory)
    if encoder_caps is None:
        return False, "не удалось определить caps аудиокодировщика"
    parser_sink = inventory.sink_caps(parser)
    if parser_sink is None:
        return False, f"у парсера {parser} нет входных caps"
    if not _caps_intersect(encoder_caps, parser_sink):
        return False, f"caps кодировщика не подходят к парсеру {parser}"
    parser_src = inventory.src_caps(parser)
    if parser_src is None:
        return False, f"у парсера {parser} нет выходных caps"
    mux_caps = inventory.mux_sink_caps(muxer, "audio")
    if mux_caps is None:
        return False, f"у мультиплексора {muxer} нет аудиовхода"
    if not _caps_intersect(parser_src, mux_caps):
        return False, f"caps парсера {parser} не пересекаются с аудиовходом {muxer}"
    return True, None


def _audio_support(container_key: str, codec: str) -> _Support:
    def compute() -> _Support:
        inventory = _get_inventory()
        spec = CONTAINERS.get(container_key)
        if spec is None:
            return _Support(
                False,
                (_issue("unknown_container", f"Неизвестный контейнер: «{container_key}»."),),
            )
        if codec not in AUDIO_ENCODERS:
            return _Support(
                False,
                (
                    _issue(
                        "unknown_audio_codec",
                        f"Неизвестный аудиокодек: «{codec}». "
                        f"Доступны: {', '.join(_label(AUDIO_LABELS, item) for item in AUDIO_CODEC_ORDER)}.",
                    ),
                ),
            )
        if codec not in spec.audio_codecs:
            allowed = ", ".join(_label(AUDIO_LABELS, item) for item in spec.audio_codecs)
            return _Support(
                False,
                (
                    _issue(
                        "unsupported_audio",
                        f"Контейнер {spec.title} не поддерживает аудиокодек "
                        f"{_label(AUDIO_LABELS, codec)}. Поддерживаемые: {allowed}.",
                        element=spec.muxer,
                    ),
                ),
            )
        muxer = spec.muxer
        if not _safe_has_factory(inventory, muxer):
            return _Support(
                False,
                (
                    _issue(
                        "missing_muxer",
                        f"Не установлен мультиплексор GStreamer {muxer} для контейнера "
                        f"{spec.title}. Установите плагин GStreamer, содержащий {muxer}.",
                        element=muxer,
                    ),
                ),
            )

        entries = AUDIO_ENCODERS[codec]
        working: list[str] = []
        missing_parsers: list[tuple[str, str]] = []
        failures: list[tuple[str, str]] = []
        installed_any = False
        for factory, _title, parser, _scale in entries:
            if not _safe_has_factory(inventory, factory):
                continue
            installed_any = True
            if not _safe_has_factory(inventory, parser):
                missing_parsers.append((factory, parser))
                continue
            ok, detail = _audio_chain_ok(inventory, factory, parser, muxer)
            if ok:
                working.append(factory)
            else:
                failures.append((factory, detail or "caps несовместимы"))
        if working:
            return _Support(True, (), tuple(working))
        if missing_parsers and not failures:
            parser = missing_parsers[0][1]
            return _Support(
                False,
                (
                    _issue(
                        "missing_parser",
                        f"Не установлен парсер GStreamer {parser} для аудиокодека "
                        f"{_label(AUDIO_LABELS, codec)}. Установите плагин GStreamer, "
                        f"содержащий {parser}.",
                        element=parser,
                    ),
                ),
            )
        if failures:
            factory, detail = failures[0]
            return _Support(
                False,
                (
                    _issue(
                        "incompatible_audio",
                        f"Аудиокодировщик {factory} несовместим с контейнером "
                        f"{spec.title} ({muxer}): {detail}.",
                        element=factory,
                    ),
                ),
            )
        expected = ", ".join(entry[0] for entry in entries)
        if not installed_any:
            message = (
                f"Не установлен аудиокодировщик для {_label(AUDIO_LABELS, codec)}. "
                f"Установите плагин GStreamer с одним из элементов: {expected}."
            )
        else:
            message = (
                f"Не удалось подобрать аудиокодировщик для {_label(AUDIO_LABELS, codec)} "
                f"и контейнера {spec.title}. Проверьте плагины: {expected}."
            )
        return _Support(False, (_issue("missing_audio_encoder", message),))

    return _cached(("audio", container_key, codec), compute)


def _check_video_selection(
    container_key: str, codec: str, encoder_preference: str = "auto"
) -> tuple[bool, str | None, tuple[str, ...], tuple[CompatibilityIssue, ...]]:
    support = _video_support(container_key, codec)
    if not support.ok:
        return False, None, (), support.issues
    preference = _normalize(encoder_preference)
    if not preference or preference == "auto":
        return True, support.encoders[0], support.encoders, ()
    inventory = _get_inventory()
    if not _safe_has_factory(inventory, preference):
        return (
            False,
            None,
            (),
            (
                _issue(
                    "missing_encoder",
                    f"Кодировщик «{preference}» не установлен.",
                    element=preference,
                ),
            ),
        )
    factory_codec = _codec_for_factory(preference)
    if factory_codec != codec:
        return (
            False,
            None,
            (),
            (
                _issue(
                    "encoder_codec_mismatch",
                    f"Кодировщик {preference} кодирует {factory_codec or 'другой кодек'}, "
                    f"а выбран видеокодек {_label(VIDEO_LABELS, codec)}.",
                    element=preference,
                ),
            ),
        )
    if preference not in support.encoders:
        spec = CONTAINERS[container_key]
        return (
            False,
            None,
            (),
            (
                _issue(
                    "incompatible_video",
                    f"Видеокодировщик {preference} несовместим с контейнером "
                    f"{spec.title} ({spec.muxer}).",
                    element=preference,
                ),
            ),
        )
    return True, preference, support.encoders, ()


def _container_missing_issue(container_key: str) -> CompatibilityIssue:
    spec = CONTAINERS[container_key]
    return _issue(
        "missing_muxer",
        f"Не установлен мультиплексор GStreamer {spec.muxer} для контейнера "
        f"{spec.title}. Установите плагин GStreamer, содержащий {spec.muxer}.",
        element=spec.muxer,
    )


def _auto_codec_order(profile: str, encoder_preference: str = "auto") -> tuple[str, ...]:
    if (profile or "").strip().lower() == "high":
        base = (CODEC_HEVC, CODEC_H264, CODEC_VP9, CODEC_AV1)
    else:
        base = (CODEC_H264, CODEC_HEVC, CODEC_VP9, CODEC_AV1)
    preference = _normalize(encoder_preference)
    if preference and preference != "auto":
        factory_codec = _codec_for_factory(preference)
        if factory_codec in PARSERS:
            return (factory_codec,) + tuple(item for item in base if item != factory_codec)
    return base


def _auto_codec_for_container(
    container_key: str, profile: str = "standard", encoder_preference: str = "auto"
) -> tuple[str | None, tuple[CompatibilityIssue, ...]]:
    def compute():
        inventory = _get_inventory()
        spec = CONTAINERS.get(container_key)
        if spec is None:
            return None, (
                _issue("unknown_container", f"Неизвестный контейнер: «{container_key}»."),
            )
        if not _safe_has_factory(inventory, spec.muxer):
            return None, (_container_missing_issue(container_key),)
        preference = _normalize(encoder_preference)
        if preference and preference != "auto":
            factory_codec = _codec_for_factory(preference)
            if factory_codec in PARSERS and factory_codec not in spec.video_codecs:
                allowed = ", ".join(_label(VIDEO_LABELS, item) for item in spec.video_codecs)
                return None, (
                    _issue(
                        "unsupported_video",
                        f"Кодировщик «{preference}» ({_label(VIDEO_LABELS, factory_codec)}) "
                        f"несовместим с контейнером {spec.title}. "
                        f"Поддерживаемые видеокодеки: {allowed}.",
                        element=preference,
                    ),
                )
        details: list[str] = []
        for codec in _auto_codec_order(profile, encoder_preference):
            if codec not in spec.video_codecs:
                continue
            support = _video_support(container_key, codec)
            if support.ok:
                return codec, ()
            for issue in support.issues:
                if issue.message not in details:
                    details.append(issue.message)
        message = f"Нет доступного видеокодека для контейнера {spec.title}."
        if details:
            message = f"{message} {'; '.join(details)}"
        return None, (_issue("no_video_codec", message),)

    return _cached(("auto_codec", container_key, profile, _normalize(encoder_preference)), compute)


def _combine_issues(groups: list[tuple[CompatibilityIssue, ...]]) -> tuple[CompatibilityIssue, ...]:
    result: list[CompatibilityIssue] = []
    seen: set[str] = set()
    for group in groups:
        for issue in group:
            if issue.message in seen:
                continue
            seen.add(issue.message)
            result.append(issue)
    return tuple(result)


def check_compatibility(
    container: str,
    video_codec: str | None = "auto",
    audio_codec: str | None = None,
    *,
    profile: str = "standard",
    encoder: str = "auto",
) -> CompatibilityResult:
    """Проверяет пару контейнер+видео или тройку контейнер+видео+аудио.

    ``video_codec=None`` пропускает проверку видео, ``audio_codec=None`` —
    проверку аудио. Значение ``"auto"`` подбирает доступный кодек под профиль
    и, при указании, предпочтительный кодировщик.
    """
    container_key = _normalize(container)
    video_req = None if video_codec is None else (_normalize(video_codec) or "auto")
    audio_req = None if audio_codec is None else (_normalize(audio_codec) or "auto")

    def fail(issues) -> CompatibilityResult:
        return CompatibilityResult(
            ok=False,
            issues=tuple(issues),
            requested_container=container_key or None,
            requested_video_codec=video_req,
            requested_audio_codec=audio_req,
        )

    spec = CONTAINERS.get(container_key)
    if spec is None:
        return fail(
            [_issue("unknown_container", f"Неизвестный контейнер: «{container_key}».")]
            if container_key
            else [_issue("unknown_container", "Контейнер не выбран.")]
        )
    inventory = _get_inventory()
    if video_req is None and not _safe_has_factory(inventory, spec.muxer):
        return fail([_container_missing_issue(container_key)])

    chosen_codec: str | None = None
    chosen_encoder: str | None = None
    if video_req is not None:
        codec = video_req
        if video_req == "auto":
            codec, issues = _auto_codec_for_container(container_key, profile, encoder)
            if codec is None:
                return fail(issues)
        ok, chosen_encoder, _encoders, issues = _check_video_selection(
            container_key, codec, encoder
        )
        if not ok:
            return fail(issues)
        chosen_codec = codec

    chosen_audio: str | None = None
    chosen_audio_encoder: str | None = None
    if audio_req is not None:
        if audio_req == "auto":
            groups = []
            for candidate in spec.audio_codecs:
                support = _audio_support(container_key, candidate)
                if support.ok:
                    chosen_audio = candidate
                    chosen_audio_encoder = support.encoders[0]
                    break
                groups.append(support.issues)
            if chosen_audio is None:
                issues = _combine_issues(groups) or (
                    _issue(
                        "no_audio_codec",
                        f"Нет доступного аудиокодека для контейнера {spec.title}.",
                    ),
                )
                return fail(issues)
        else:
            support = _audio_support(container_key, audio_req)
            if not support.ok:
                return fail(support.issues)
            chosen_audio = audio_req
            chosen_audio_encoder = support.encoders[0]

    return CompatibilityResult(
        ok=True,
        container=container_key,
        container_spec=spec,
        video_codec=chosen_codec,
        video_encoder=chosen_encoder,
        audio_codec=chosen_audio,
        audio_encoder=chosen_audio_encoder,
        requested_container=container_key,
        requested_video_codec=video_req,
        requested_audio_codec=audio_req,
    )


def _resolve_video(
    container_req: str,
    video_req: str,
    profile: str,
    encoder_preference: str,
    adjustments: list[str],
) -> tuple[tuple[str, str, str, tuple[str, ...]] | None, tuple[CompatibilityIssue, ...]]:
    if video_req == "auto":
        if container_req != "auto":
            spec = CONTAINERS.get(container_req)
            if spec is None:
                return None, (
                    _issue("unknown_container", f"Неизвестный контейнер: «{container_req}»."),
                )
            inventory = _get_inventory()
            if not _safe_has_factory(inventory, spec.muxer):
                return None, (_container_missing_issue(container_req),)
            preference = _normalize(encoder_preference)
            if preference and preference != "auto":
                factory_codec = _codec_for_factory(preference)
                if factory_codec in PARSERS and factory_codec not in spec.video_codecs:
                    allowed = ", ".join(
                        _label(VIDEO_LABELS, item) for item in spec.video_codecs
                    )
                    return None, (
                        _issue(
                            "unsupported_video",
                            f"Кодировщик «{preference}» ({_label(VIDEO_LABELS, factory_codec)}) "
                            f"несовместим с контейнером {spec.title}. "
                            f"Поддерживаемые видеокодеки: {allowed}.",
                            element=preference,
                        ),
                    )
            groups: list[tuple[CompatibilityIssue, ...]] = []
            for codec in _auto_codec_order(profile, encoder_preference):
                if codec not in spec.video_codecs:
                    continue
                ok, encoder, encoders, issues = _check_video_selection(
                    container_req, codec, encoder_preference
                )
                if ok:
                    return (container_req, codec, encoder, encoders), ()
                groups.append(issues)
            issues = _combine_issues(groups)
            message = f"Нет доступного видеокодека для контейнера {spec.title}."
            if issues:
                message = f"{message} {issues[0].message}"
            return None, (_issue("no_video_codec", message),)

        groups = []
        for codec in _auto_codec_order(profile, encoder_preference):
            for container_key in CONTAINER_ORDER:
                if codec not in CONTAINERS[container_key].video_codecs:
                    continue
                ok, encoder, encoders, issues = _check_video_selection(
                    container_key, codec, encoder_preference
                )
                if ok:
                    return (container_key, codec, encoder, encoders), ()
                groups.append(issues)
        issues = _combine_issues(groups)
        message = "Нет доступного сочетания контейнера и видеокодека GStreamer."
        if issues:
            message = f"{message} {issues[0].message}"
        return None, (_issue("no_video_codec", message),)

    if video_req not in PARSERS:
        return None, (
            _issue(
                "unknown_video_codec",
                f"Неизвестный видеокодек: «{video_req}». "
                f"Доступны: {', '.join(_label(VIDEO_LABELS, item) for item in VIDEO_CODEC_ORDER)}.",
            ),
        )

    if container_req == "auto":
        container_order = list(CONTAINER_ORDER)
    else:
        container_order = [container_req] + [
            key for key in CONTAINER_ORDER if key != container_req
        ]
    groups: list[tuple[CompatibilityIssue, ...]] = []
    for container_key in container_order:
        if container_key not in CONTAINERS:
            groups.append(
                (_issue("unknown_container", f"Неизвестный контейнер: «{container_key}»."),)
            )
            continue
        ok, encoder, encoders, issues = _check_video_selection(
            container_key, video_req, encoder_preference
        )
        if ok:
            if container_req != "auto" and container_key != container_req:
                spec = CONTAINERS[container_key]
                first = groups[0][0] if groups and groups[0] else None
                reason = first.message if first else (
                    f"Контейнер {container_req} несовместим с видеокодеком "
                    f"{_label(VIDEO_LABELS, video_req)}."
                )
                adjustments.append(f"{reason} Использован контейнер {spec.title}.")
            return (container_key, video_req, encoder, encoders), ()
        groups.append(issues)
    issues = _combine_issues(groups)
    if not issues:
        issues = (
            _issue(
                "no_container",
                f"Нет доступного контейнера GStreamer для видеокодека "
                f"{_label(VIDEO_LABELS, video_req)}.",
            ),
        )
    return None, issues


def _resolve_audio(
    container_key: str,
    audio_req: str,
    adjustments: list[str],
) -> tuple[tuple[str, str] | None, tuple[CompatibilityIssue, ...]]:
    spec = CONTAINERS[container_key]
    if audio_req == "auto":
        candidates = list(spec.audio_codecs)
    elif audio_req not in AUDIO_ENCODERS:
        return None, (
            _issue(
                "unknown_audio_codec",
                f"Неизвестный аудиокодек: «{audio_req}». "
                f"Доступны: {', '.join(_label(AUDIO_LABELS, item) for item in AUDIO_CODEC_ORDER)}.",
            ),
        )
    else:
        candidates = [audio_req] + [
            codec for codec in spec.audio_codecs if codec != audio_req
        ]

    groups: list[tuple[CompatibilityIssue, ...]] = []
    for codec in candidates:
        support = _audio_support(container_key, codec)
        if support.ok:
            if audio_req != "auto" and codec != audio_req:
                first = groups[0][0] if groups and groups[0] else None
                reason = first.message if first else (
                    f"Аудиокодек {_label(AUDIO_LABELS, audio_req)} несовместим "
                    f"с контейнером {spec.title}."
                )
                adjustments.append(
                    f"{reason} Использован аудиокодек {_label(AUDIO_LABELS, codec)}."
                )
            return (codec, support.encoders[0]), ()
        groups.append(support.issues)
    issues = _combine_issues(groups)
    if not issues:
        issues = (
            _issue(
                "no_audio_codec",
                f"Нет доступного аудиокодека для контейнера {spec.title}.",
            ),
        )
    return None, issues


def resolve_compatibility(
    container: str = "auto",
    video_codec: str | None = "auto",
    audio_codec: str | None = None,
    *,
    profile: str = "standard",
    encoder: str = "auto",
) -> CompatibilityResult:
    """Подбирает совместимую комбинацию с однозначным запасным вариантом.

    При невозможности подобрать вариант возвращает ``ok=False``, пустые поля
    выбора и понятную причину в ``issues``/``reason``. При замене контейнера
    или аудиокодека причина замены сохраняется в ``adjustments``.
    """
    container_req = _normalize(container) or "auto"
    video_req = None if video_codec is None else (_normalize(video_codec) or "auto")
    audio_req = None if audio_codec is None else (_normalize(audio_codec) or "auto")

    def fail(issues, adjustments: list[str] | None = None) -> CompatibilityResult:
        return CompatibilityResult(
            ok=False,
            issues=tuple(issues),
            adjustments=tuple(adjustments or ()),
            requested_container=container_req,
            requested_video_codec=video_req,
            requested_audio_codec=audio_req,
        )

    if container_req != "auto" and container_req not in CONTAINERS:
        return fail(
            [_issue("unknown_container", f"Неизвестный контейнер: «{container_req}».")]
        )

    adjustments: list[str] = []
    container_key: str | None = None
    chosen_codec: str | None = None
    chosen_encoder: str | None = None

    if video_req is not None:
        resolved, issues = _resolve_video(
            container_req, video_req, profile, encoder, adjustments
        )
        if resolved is None:
            return fail(issues, adjustments)
        container_key, chosen_codec, chosen_encoder, _encoders = resolved
    else:
        if container_req == "auto":
            inventory = _get_inventory()
            for key in CONTAINER_ORDER:
                spec = CONTAINERS[key]
                if _safe_has_factory(inventory, spec.muxer):
                    container_key = key
                    break
            if container_key is None:
                return fail(
                    [
                        _issue(
                            "no_container",
                            "Нет доступного мультиплексора GStreamer ни для одного контейнера.",
                        )
                    ]
                )
        else:
            inventory = _get_inventory()
            if not _safe_has_factory(inventory, CONTAINERS[container_req].muxer):
                return fail([_container_missing_issue(container_req)])
            container_key = container_req

    spec = CONTAINERS[container_key]
    chosen_audio: str | None = None
    chosen_audio_encoder: str | None = None
    if audio_req is not None:
        audio_resolved, issues = _resolve_audio(container_key, audio_req, adjustments)
        if audio_resolved is None:
            return fail(issues, adjustments)
        chosen_audio, chosen_audio_encoder = audio_resolved

    return CompatibilityResult(
        ok=True,
        container=container_key,
        container_spec=spec,
        video_codec=chosen_codec,
        video_encoder=chosen_encoder,
        audio_codec=chosen_audio,
        audio_encoder=chosen_audio_encoder,
        adjustments=tuple(adjustments),
        requested_container=container_req,
        requested_video_codec=video_req,
        requested_audio_codec=audio_req,
    )


def resolve_audio(container: str, audio_codec: str = "auto") -> CompatibilityResult:
    """Подбирает аудиокодек для контейнера (с допустимой заменой)."""
    container_key = _normalize(container)
    audio_req = _normalize(audio_codec) or "auto"

    def fail(issues, adjustments: list[str] | None = None) -> CompatibilityResult:
        return CompatibilityResult(
            ok=False,
            issues=tuple(issues),
            adjustments=tuple(adjustments or ()),
            requested_container=container_key or None,
            requested_audio_codec=audio_req,
        )

    spec = CONTAINERS.get(container_key)
    if spec is None:
        return fail(
            [
                _issue(
                    "unknown_container",
                    f"Неизвестный контейнер: «{container_key}»."
                    if container_key
                    else "Контейнер не выбран.",
                )
            ]
        )
    adjustments: list[str] = []
    resolved, issues = _resolve_audio(container_key, audio_req, adjustments)
    if resolved is None:
        return fail(issues, adjustments)
    audio, encoder = resolved
    return CompatibilityResult(
        ok=True,
        container=container_key,
        container_spec=spec,
        audio_codec=audio,
        audio_encoder=encoder,
        adjustments=tuple(adjustments),
        requested_container=container_key,
        requested_audio_codec=audio_req,
    )


def container_available(container: str) -> bool:
    key = _normalize(container)
    if key not in CONTAINERS:
        return False

    def compute() -> bool:
        inventory = _get_inventory()
        spec = CONTAINERS[key]
        if not _safe_has_factory(inventory, spec.muxer):
            return False
        try:
            return inventory.mux_sink_caps(spec.muxer, "video") is not None
        except Exception:  # noqa: BLE001
            return False

    return bool(_cached(("container_available", key), compute))


def audio_encoder_available(codec: str) -> bool:
    key = _normalize(codec)
    if key not in AUDIO_ENCODERS:
        return False

    def compute() -> bool:
        inventory = _get_inventory()
        for factory, _title, parser, _scale in AUDIO_ENCODERS[key]:
            if not _safe_has_factory(inventory, factory):
                continue
            if not _safe_has_factory(inventory, parser):
                continue
            if _caps_intersect(inventory.src_caps(factory), inventory.sink_caps(parser)):
                return True
        return False

    return bool(_cached(("audio_encoder_available", key), compute))


def available_containers(
    video_codec: str = "auto",
    *,
    profile: str = "standard",
    encoder: str = "auto",
) -> tuple[str, ...]:
    """Возвращает контейнеры, совместимые с видеокодеком (по умолчанию auto)."""
    requested = _normalize(video_codec) or "auto"

    def compute() -> tuple[str, ...]:
        if requested != "auto":
            if requested not in PARSERS:
                return ()
            return tuple(
                key for key in CONTAINER_ORDER if _video_support(key, requested).ok
            )
        preference = _normalize(encoder)
        if preference and preference != "auto":
            codec = _codec_for_factory(preference)
            if codec in PARSERS:
                return tuple(
                    key for key in CONTAINER_ORDER if _video_support(key, codec).ok
                )
            return ()
        codecs = set(_auto_codec_order(profile, encoder))
        return tuple(
            key
            for key in CONTAINER_ORDER
            if any(
                codec in CONTAINERS[key].video_codecs and _video_support(key, codec).ok
                for codec in codecs
            )
        )

    return _cached(("containers", requested, profile, _normalize(encoder)), compute)


def available_video_codecs(container: str) -> tuple[str, ...]:
    key = _normalize(container)

    def compute() -> tuple[str, ...]:
        spec = CONTAINERS.get(key)
        if spec is None:
            return ()
        return tuple(
            codec for codec in spec.video_codecs if _video_support(key, codec).ok
        )

    return _cached(("video_codecs", key), compute)


def available_audio_codecs(container: str) -> tuple[str, ...]:
    key = _normalize(container)

    def compute() -> tuple[str, ...]:
        spec = CONTAINERS.get(key)
        if spec is None:
            return ()
        return tuple(
            codec for codec in spec.audio_codecs if _audio_support(key, codec).ok
        )

    return _cached(("audio_codecs", key), compute)


def video_encoders_for(container: str, video_codec: str) -> tuple[str, ...]:
    """Установленные видеокодировщики, совместимые с контейнером, по порядку предпочтения."""
    support = _video_support(_normalize(container), _normalize(video_codec))
    return support.encoders if support.ok else ()


def audio_encoders_for(container: str, audio_codec: str) -> tuple[str, ...]:
    """Установленные аудиокодировщики, совместимые с контейнером."""
    support = _audio_support(_normalize(container), _normalize(audio_codec))
    return support.encoders if support.ok else ()
