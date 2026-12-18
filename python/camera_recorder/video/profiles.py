"""Три профиля записи и единый подбор совместимых режимов камеры."""

from __future__ import annotations
from ..i18n import _

from dataclasses import dataclass

from ..camera.v4l2 import VideoMode

PROFILE_MINIMAL = "minimal"
PROFILE_STANDARD = "standard"
PROFILE_HIGH = "high"
PROFILE_ORDER = (PROFILE_MINIMAL, PROFILE_STANDARD, PROFILE_HIGH)

LEGACY_PROFILE_MAP = {
    "small": PROFILE_MINIMAL,
    "economy": PROFILE_MINIMAL,
    "minimal": PROFILE_MINIMAL,
    "balanced": PROFILE_STANDARD,
    "standard": PROFILE_STANDARD,
    "smooth": PROFILE_STANDARD,
    "max": PROFILE_HIGH,
    "high": PROFILE_HIGH,
}


class ModeSelectionError(ValueError):
    """Выбранная комбинация режима камеры недоступна."""


@dataclass(frozen=True)
class ModePlan:
    width: int
    height: int
    capture_fps: int
    target_fps: int
    mjpeg: bool = False
    format: str = ""

    def __post_init__(self) -> None:
        code = self.format.strip().upper() or ("MJPG" if self.mjpeg else "YUYV")
        if code in ("JPEG", "MJPG"):
            code = "MJPG"
        if code == "YUY2":
            code = "YUYV"
        is_mjpeg = code == "MJPG"
        if self.mjpeg and not is_mjpeg:
            code, is_mjpeg = "MJPG", True
        object.__setattr__(self, "format", code)
        object.__setattr__(self, "mjpeg", is_mjpeg)

    @property
    def label(self) -> str:
        text = f"{self.width}×{self.height}@{self.target_fps} {self.format}"
        if self.capture_fps != self.target_fps:
            text += _(' (захват {})').format(self.capture_fps)
        return text

    @property
    def key(self) -> tuple[int, int, int, int, str]:
        return (self.width, self.height, self.capture_fps, self.target_fps, self.format)


@dataclass(frozen=True)
class ProfileSpec:
    key: str
    title: str
    target_width: int
    target_height: int
    target_fps: int
    bitrate_kbps: int
    description: str


PROFILES: dict[str, ProfileSpec] = {
    PROFILE_MINIMAL: ProfileSpec(
        PROFILE_MINIMAL,
        "Минимальный",
        0,
        0,
        12,
        220,
        "Минимальное поддерживаемое разрешение, низкая частота кадров и низкий битрейт",
    ),
    PROFILE_STANDARD: ProfileSpec(
        PROFILE_STANDARD,
        "Стандарт",
        1280,
        720,
        25,
        1200,
        "Повседневная запись: разумное разрешение, H.264 и умеренный битрейт",
    ),
    PROFILE_HIGH: ProfileSpec(
        PROFILE_HIGH,
        "Высокое качество",
        1920,
        1080,
        30,
        4000,
        "Максимальное разрешение и высокая частота кадров в пределах возможностей камеры",
    ),
}


def normalize_profile(kind: str | None) -> str:
    if not kind:
        return PROFILE_STANDARD
    return LEGACY_PROFILE_MAP.get(str(kind).strip().lower(), PROFILE_STANDARD)


def profile_spec(kind: str) -> ProfileSpec:
    return PROFILES[normalize_profile(kind)]


def profile_title(kind: str) -> str:
    return _(profile_spec(kind).title)


def profile_description(kind: str) -> str:
    return _(profile_spec(kind).description)


def available_resolutions(modes: list[VideoMode] | tuple[VideoMode, ...]) -> list[tuple[int, int]]:
    return sorted({(mode.width, mode.height) for mode in modes}, key=lambda item: (item[0] * item[1], item))


def available_formats(
    modes: list[VideoMode] | tuple[VideoMode, ...],
    width: int | None = None,
    height: int | None = None,
) -> list[str]:
    subset = [
        mode
        for mode in modes
        if (width is None or mode.width == width) and (height is None or mode.height == height)
    ]
    order = {"YUYV": 0, "MJPG": 1}
    return sorted({mode.format for mode in subset}, key=lambda code: (order.get(code, 2), code))


def available_fps(
    modes: list[VideoMode] | tuple[VideoMode, ...],
    width: int,
    height: int,
    format: str | None = None,
) -> list[int]:
    code = format.strip().upper() if format else None
    return sorted(
        {
            mode.fps
            for mode in modes
            if mode.width == width
            and mode.height == height
            and (code is None or mode.format == code)
        }
    )


def find_mode(
    modes: list[VideoMode] | tuple[VideoMode, ...],
    width: int,
    height: int,
    fps: int | None = None,
    format: str | None = None,
) -> VideoMode:
    """Строгая проверка ручного выбора: без молчаливой подмены параметров."""
    if not modes:
        raise ModeSelectionError(_('камера не сообщила доступные режимы'))
    same_size = [mode for mode in modes if mode.width == width and mode.height == height]
    if not same_size:
        resolutions = ", ".join(f"{w}×{h}" for w, h in available_resolutions(modes))
        raise ModeSelectionError(
            _('разрешение {}×{} не поддерживается камерой; доступны: {}').format(width, height, resolutions)
        )
    code = format.strip().upper() if format else None
    if code:
        if code == "MJPEG":
            code = "MJPG"
        same_size = [mode for mode in same_size if mode.format == code]
        if not same_size:
            formats = ", ".join(available_formats(modes, width, height))
            raise ModeSelectionError(
                _('формат {} недоступен для {}×{}; доступны: {}').format(code, width, height, formats)
            )
    if fps is not None:
        exact = [mode for mode in same_size if mode.fps == fps]
        if not exact:
            rates = ", ".join(str(value) for value in available_fps(
                modes, width, height, code or (same_size[0].format if same_size else None)
            ))
            raise ModeSelectionError(
                _('частота {} кадров/с недоступна для выбранного режима; доступны: {}').format(fps, rates)
            )
        same_size = exact
    return max(same_size, key=lambda mode: (mode.fps, mode.format != "MJPG"))


def plan_from_mode(mode: VideoMode, target_fps: int | None = None) -> ModePlan:
    target = min(mode.fps, max(1, target_fps)) if target_fps else mode.fps
    return ModePlan(mode.width, mode.height, mode.fps, target, mode.mjpeg, mode.format)


def resolve_manual_mode(
    modes: list[VideoMode] | tuple[VideoMode, ...],
    width: int,
    height: int,
    fps: int | None = None,
    format: str | None = None,
) -> ModePlan:
    """Превращает ручной выбор пользователя в точный ModePlan или объясняет отказ."""
    return plan_from_mode(find_mode(modes, width, height, fps, format))


def _choose_format_and_fps(candidates: list[VideoMode], target_fps: int) -> VideoMode:
    target = max(1, target_fps)
    raw_enough = [mode for mode in candidates if not mode.mjpeg and mode.fps >= target]
    if raw_enough:
        return min(raw_enough, key=lambda item: (item.fps, item.format))
    enough = [mode for mode in candidates if mode.fps >= target]
    if enough:
        return min(enough, key=lambda item: (item.fps, item.mjpeg))
    # Ни один формат не даёт нужный FPS: берём максимально возможный,
    # предпочитая при равенстве несжатый поток.
    return max(candidates, key=lambda item: (item.fps, not item.mjpeg, item.format == "YUYV"))


def plan_mode(
    modes: list[VideoMode] | tuple[VideoMode, ...],
    width: int,
    height: int,
    fps: int,
    format: str | None = None,
) -> ModePlan:
    if not modes:
        raise ModeSelectionError(_('камера не сообщила ни одного режима'))
    pool = list(modes)
    if format:
        code = format.strip().upper()
        if code == "MJPEG":
            code = "MJPG"
        filtered = [mode for mode in pool if mode.format == code]
        if not filtered:
            raise ModeSelectionError(_('формат {} не поддерживается камерой').format(code))
        pool = filtered

    exact = [mode for mode in pool if mode.width == width and mode.height == height]
    if exact:
        candidates = exact
    else:
        area = max(1, width * height)
        smaller = [mode for mode in pool if mode.pixels <= area]
        if smaller:
            best = max(mode.pixels for mode in smaller)
            candidates = [mode for mode in smaller if mode.pixels == best]
        else:
            best = min(mode.pixels for mode in pool)
            candidates = [mode for mode in pool if mode.pixels == best]

    chosen = _choose_format_and_fps(candidates, fps)
    target = min(max(1, fps), chosen.fps)
    if target == fps and chosen.fps < fps:
        target = chosen.fps
    return ModePlan(chosen.width, chosen.height, chosen.fps, target, chosen.mjpeg, chosen.format)


def _minimal_plan(modes: list[VideoMode]) -> tuple[ModePlan, int]:
    usable = [mode for mode in modes if mode.width >= 320 and mode.height >= 180]
    pool = usable or list(modes)
    min_area = min(mode.pixels for mode in pool)
    smallest = [mode for mode in pool if mode.pixels == min_area]

    # Сначала ищем щадящий FPS 10..15; если камера его не даёт — ближайший
    # разумный вариант, но не выбираем заведомо непригодные 1–2 кадра/с.
    gentle = [mode for mode in smallest if 10 <= mode.fps <= 15]
    if gentle:
        chosen = max(gentle, key=lambda mode: (not mode.mjpeg, -mode.fps))
    else:
        adequate = [mode for mode in smallest if mode.fps >= 10]
        if adequate:
            chosen = min(adequate, key=lambda mode: (mode.fps, mode.mjpeg))
        else:
            chosen = max(smallest, key=lambda mode: (mode.fps, not mode.mjpeg))
    target = chosen.fps if chosen.fps <= 12 else 12
    if chosen.fps < 10:
        target = chosen.fps
    plan = ModePlan(chosen.width, chosen.height, chosen.fps, target, chosen.mjpeg, chosen.format)
    bitrate = max(180, min(450, int(210 + chosen.pixels / 5000)))
    return plan, bitrate


def _standard_plan(modes: list[VideoMode]) -> tuple[ModePlan, int]:
    spec = PROFILES[PROFILE_STANDARD]
    resolutions = available_resolutions(modes)
    target_area = spec.target_width * spec.target_height
    exact = [item for item in resolutions if item == (spec.target_width, spec.target_height)]
    if exact:
        width, height = exact[0]
    else:
        below = [item for item in resolutions if item[0] * item[1] <= target_area]
        if below:
            width, height = max(below, key=lambda item: item[0] * item[1])
        else:
            width, height = min(resolutions, key=lambda item: item[0] * item[1])
    plan = plan_mode(modes, width, height, spec.target_fps)
    factor = (plan.width * plan.height * max(1, plan.target_fps)) / (
        spec.target_width * spec.target_height * spec.target_fps
    )
    bitrate = max(450, min(3500, int(spec.bitrate_kbps * max(0.35, factor))))
    return plan, bitrate


def _high_plan(modes: list[VideoMode]) -> tuple[ModePlan, int]:
    spec = PROFILES[PROFILE_HIGH]
    max_area = max(mode.pixels for mode in modes)
    largest = [mode for mode in modes if mode.pixels == max_area]
    suitable = [mode for mode in largest if 10 <= mode.fps <= 60]
    pool = suitable or largest
    chosen = max(pool, key=lambda mode: (mode.fps, not mode.mjpeg, mode.format == "YUYV"))
    target = min(chosen.fps, 60)
    plan = ModePlan(chosen.width, chosen.height, chosen.fps, target, chosen.mjpeg, chosen.format)
    reference = 1920 * 1080 * 30
    factor = (plan.width * plan.height * max(1, target)) / reference
    bitrate = max(1200, min(16000, int(spec.bitrate_kbps * max(0.35, factor))))
    return plan, bitrate


def build_plan(
    kind: str,
    modes: list[VideoMode] | tuple[VideoMode, ...],
) -> tuple[ModePlan, int]:
    """Строит план профиля только из реально поддерживаемых камерой режимов."""
    if not modes:
        raise ModeSelectionError(_('нет режимов камеры'))
    key = normalize_profile(kind)
    if key == PROFILE_MINIMAL:
        return _minimal_plan(list(modes))
    if key == PROFILE_HIGH:
        return _high_plan(list(modes))
    return _standard_plan(list(modes))


def scaled_bitrate(plan: ModePlan, base: int) -> int:
    """Совместимый помощник для ручного битрейта вне build_plan."""
    reference = 1280 * 720
    factor = (plan.width * plan.height) / reference
    return max(120, min(20_000, int(base * max(0.35, min(2.0, factor)))))
