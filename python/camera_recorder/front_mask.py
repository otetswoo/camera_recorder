"""Доступные рамки-маски для фронтальной камеры."""

from __future__ import annotations

from .i18n import _

MASK_RECTANGLE = "rectangle"
MASK_ROUNDED = "rounded"
MASK_CIRCLE = "circle"
MASK_ORDER = (MASK_RECTANGLE, MASK_ROUNDED, MASK_CIRCLE)
DEFAULT_MASK = MASK_ROUNDED

MASK_POSITION_TOP_LEFT = "top-left"
MASK_POSITION_TOP_CENTER = "top-center"
MASK_POSITION_TOP_RIGHT = "top-right"
MASK_POSITION_BOTTOM_LEFT = "bottom-left"
MASK_POSITION_BOTTOM_CENTER = "bottom-center"
MASK_POSITION_BOTTOM_RIGHT = "bottom-right"
MASK_POSITION_ORDER = (
    MASK_POSITION_TOP_LEFT,
    MASK_POSITION_TOP_CENTER,
    MASK_POSITION_TOP_RIGHT,
    MASK_POSITION_BOTTOM_LEFT,
    MASK_POSITION_BOTTOM_CENTER,
    MASK_POSITION_BOTTOM_RIGHT,
)
DEFAULT_MASK_POSITION = MASK_POSITION_TOP_RIGHT
MIN_MASK_SIZE = 10
MAX_MASK_SIZE = 60
DEFAULT_MASK_SIZE = 30

# Значения из ранних версий сохраняют совместимость конфигурации.
LEGACY_MASKS = {
    "none": MASK_RECTANGLE,
    "rect": MASK_RECTANGLE,
    "square": MASK_ROUNDED,
    "oval": MASK_CIRCLE,
}

MASK_TITLES = {
    MASK_RECTANGLE: "Прямоугольник",
    MASK_ROUNDED: "Скруглённый прямоугольник",
    MASK_CIRCLE: "Круг",
}

MASK_POSITION_TITLES = {
    MASK_POSITION_TOP_LEFT: "В левом верхнем углу",
    MASK_POSITION_TOP_CENTER: "Сверху по центру",
    MASK_POSITION_TOP_RIGHT: "В правом верхнем углу",
    MASK_POSITION_BOTTOM_LEFT: "В левом нижнем углу",
    MASK_POSITION_BOTTOM_CENTER: "Снизу по центру",
    MASK_POSITION_BOTTOM_RIGHT: "В правом нижнем углу",
}


def normalize_mask(value: str | None) -> str:
    key = str(value or "").strip().lower()
    key = LEGACY_MASKS.get(key, key)
    return key if key in MASK_ORDER else DEFAULT_MASK


def mask_title(key: str | None) -> str:
    normalized = normalize_mask(key)
    return _(MASK_TITLES[normalized])


def mask_labels() -> list[str]:
    return [mask_title(key) for key in MASK_ORDER]


def normalize_mask_position(value: str | None) -> str:
    key = str(value or "").strip().lower().replace("_", "-")
    aliases = {"top": MASK_POSITION_TOP_CENTER, "bottom": MASK_POSITION_BOTTOM_CENTER,
               "left": MASK_POSITION_TOP_LEFT, "right": MASK_POSITION_TOP_RIGHT}
    key = aliases.get(key, key)
    return key if key in MASK_POSITION_ORDER else DEFAULT_MASK_POSITION


def mask_position_title(key: str | None) -> str:
    normalized = normalize_mask_position(key)
    return _(MASK_POSITION_TITLES[normalized])


def mask_position_labels() -> list[str]:
    return [mask_position_title(key) for key in MASK_POSITION_ORDER]


def normalize_mask_size(value) -> int:
    try:
        size = int(round(float(value)))
    except (TypeError, ValueError):
        size = DEFAULT_MASK_SIZE
    return max(MIN_MASK_SIZE, min(MAX_MASK_SIZE, size))
