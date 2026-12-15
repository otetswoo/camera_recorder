"""Профили записи, построенные из реальных режимов камеры."""

from __future__ import annotations

from dataclasses import dataclass

from ..camera.v4l2 import VideoMode


@dataclass(frozen=True)
class ModePlan:
    width: int
    height: int
    capture_fps: int
    target_fps: int
    mjpeg: bool = False

    @property
    def label(self) -> str:
        text = f"{self.width}×{self.height}@{self.target_fps}"
        if self.capture_fps != self.target_fps:
            text += f" (камера {self.capture_fps})"
        if self.mjpeg:
            text += " MJPEG"
        return text


@dataclass(frozen=True)
class ProfileSpec:
    key: str
    title: str
    width: int
    height: int
    fps: int
    bitrate_kbps: int
    description: str


PROFILES: dict[str, ProfileSpec] = {
    "economy": ProfileSpec("economy", "Экономный", 640, 480, 15, 400, "Небольшой файл, умеренная нагрузка"),
    "balanced": ProfileSpec("balanced", "Сбалансированный", 1280, 720, 25, 1000, "Обычная запись"),
    "high": ProfileSpec("high", "Высокое качество", 1920, 1080, 30, 2500, "Полное HD"),
    "smooth": ProfileSpec("smooth", "Плавное видео", 1280, 720, 60, 1500, "Максимальная частота кадров"),
    "max": ProfileSpec("max", "Максимальное разрешение", 0, 0, 30, 4000, "Наибольшее разрешение камеры"),
    "small": ProfileSpec("small", "Минимальный размер файла", 0, 0, 15, 250, "Минимум разрешения и битрейта"),
}

PROFILE_ORDER = ("economy", "balanced", "high", "smooth", "max", "small")


def profile_spec(kind: str) -> ProfileSpec:
    return PROFILES.get(kind, PROFILES["balanced"])


def plan_mode(modes: list[VideoMode] | tuple[VideoMode, ...], width: int, height: int, fps: int) -> ModePlan:
    if not modes:
        raise ValueError("камера не сообщила ни одного режима")
    exact = [mode for mode in modes if mode.width == width and mode.height == height]
    if exact:
        candidates = exact
    else:
        area = width * height
        smaller = [mode for mode in modes if mode.pixels <= area]
        if smaller:
            best = max(mode.pixels for mode in smaller)
            candidates = [mode for mode in smaller if mode.pixels == best]
        else:
            candidates = list(modes)

    target = max(1, fps)
    raw = [mode for mode in candidates if not mode.mjpeg and mode.fps >= target]
    if raw:
        mode = min(raw, key=lambda item: item.fps)
        return ModePlan(mode.width, mode.height, mode.fps, target, False)
    mjpeg = [mode for mode in candidates if mode.mjpeg and mode.fps >= target]
    if mjpeg:
        mode = min(mjpeg, key=lambda item: item.fps)
        return ModePlan(mode.width, mode.height, mode.fps, target, True)
    mode = max(candidates, key=lambda item: (item.fps, not item.mjpeg))
    return ModePlan(mode.width, mode.height, mode.fps, min(target, mode.fps), mode.mjpeg)


def build_plan(kind: str, modes: list[VideoMode] | tuple[VideoMode, ...]) -> tuple[ModePlan, int]:
    spec = profile_spec(kind)
    if not modes:
        raise ValueError("нет режимов камеры")

    if kind == "small":
        area = min(mode.pixels for mode in modes)
        smallest = [mode for mode in modes if mode.pixels == area]
        suitable = [mode for mode in smallest if mode.fps >= 10]
        chosen = max(suitable or smallest, key=lambda mode: mode.fps)
        plan = ModePlan(chosen.width, chosen.height, chosen.fps, min(15, chosen.fps), chosen.mjpeg)
        return plan, 250

    if kind == "max":
        area = max(mode.pixels for mode in modes)
        largest = [mode for mode in modes if mode.pixels == area]
        mode = max(largest, key=lambda item: (item.fps, not item.mjpeg))
        bitrate = max(2000, min(12000, int(mode.pixels * mode.fps / 1000 * 0.06)))
        return ModePlan(mode.width, mode.height, mode.fps, mode.fps, mode.mjpeg), bitrate

    if kind == "smooth":
        mode = plan_mode(modes, 1280, 720, 60)
        # Если 720p нет, выбираем разрешение с максимальным fps.
        best_fps = max(item.fps for item in modes)
        if mode.target_fps < best_fps and best_fps >= 30:
            by_fps = [item for item in modes if item.fps == best_fps]
            chosen = min(by_fps, key=lambda item: item.pixels)
            mode = ModePlan(chosen.width, chosen.height, chosen.fps, chosen.fps, chosen.mjpeg)
        return mode, 1500

    plan = plan_mode(modes, spec.width, spec.height, spec.fps)
    return plan, spec.bitrate_kbps


def scaled_bitrate(plan: ModePlan, base: int) -> int:
    """Корректирует битрейт под разрешение, сохраняя порядок профиля."""
    reference = 1280 * 720
    factor = (plan.width * plan.height) / reference
    return max(120, min(20_000, int(base * max(0.35, min(2.0, factor)))))
