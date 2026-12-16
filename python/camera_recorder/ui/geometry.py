"""Геометрия минималистичного окна и адаптивных состояний интерфейса."""

from __future__ import annotations

from dataclasses import dataclass

ADAPTIVE_THRESHOLDS = (("large", 960), ("medium", 700), ("compact", 480))
ADAPTIVE_HEIGHT_THRESHOLDS = (("large", 560), ("medium", 400), ("compact", 250))
MIN_WINDOW_WIDTH = 320
MIN_WINDOW_HEIGHT = 240
EDGE_DRAG_MARGIN = 10


def aspect_ratio(width: int, height: int) -> float:
    if width <= 0 or height <= 0:
        return 16 / 9
    return width / height


def _state_for(value: int, thresholds: tuple[tuple[str, int], ...]) -> str:
    for name, threshold in thresholds:
        if value >= threshold:
            return name
    return "tiny"


def adaptive_state(width: int, height: int | None = None) -> str:
    """Возвращает состояние интерфейса по фактическим размерам окна."""
    state = _state_for(int(width), ADAPTIVE_THRESHOLDS)
    if height is not None and height > 0:
        height_state = _state_for(int(height), ADAPTIVE_HEIGHT_THRESHOLDS)
        order = ("large", "medium", "compact", "tiny")
        state = order[max(order.index(state), order.index(height_state))]
    return state


@dataclass(frozen=True)
class WindowSize:
    width: int
    height: int
    aspect: float
    state: str


def fit_window_size(
    video_width: int,
    video_height: int,
    available_width: int,
    available_height: int,
    preferred_width: int | None = None,
    min_width: int = MIN_WINDOW_WIDTH,
    min_height: int = MIN_WINDOW_HEIGHT,
) -> WindowSize:
    """Подбирает размер окна с сохранением пропорций видео (режим «Вписать»).

    Окно ограничивается доступной областью, но не искажает пропорции: если
    ширина упирается в предел, высота пересчитывается, и наоборот.
    """
    if video_width <= 0 or video_height <= 0:
        video_width, video_height = 16, 9
    if available_width <= 0 or available_height <= 0:
        available_width, available_height = 1280, 720
    aspect = video_width / video_height
    max_width = max(min_width, int(available_width))
    max_height = max(min_height, int(available_height))

    width = int(preferred_width) if preferred_width and preferred_width > 0 else max_width
    width = max(min_width, min(max_width, width))
    height = max(1, round(width / aspect))

    if height > max_height:
        height = max_height
        width = max(1, round(height * aspect))
    if width > max_width:
        width = max_width
        height = max(1, round(width / aspect))
    if width < min_width:
        width = min_width
        height = max(1, round(width / aspect))
    if height < min_height:
        height = min_height
        width = max(1, round(height * aspect))
        if width > max_width:
            width = max_width
            height = max(1, round(width / aspect))

    # После всех ограничений размеры могут снова выйти за пределы доступной
    # области только в вырожденном случае (min > available). Не искажаем кадр:
    # уменьшаем обе стороны одновременно.
    if width > max_width or height > max_height:
        scale = min(max_width / width, max_height / height)
        width = max(1, int(width * scale))
        height = max(1, int(height * scale))

    return WindowSize(width, height, aspect, adaptive_state(width, height))


def is_edge_position(x: float, y: float, width: int, height: int, margin: int = EDGE_DRAG_MARGIN) -> bool:
    """Края и углы окна не должны запускать перемещение (там resize)."""
    if width <= 0 or height <= 0:
        return True
    return x < margin or y < margin or x > width - margin or y > height - margin
