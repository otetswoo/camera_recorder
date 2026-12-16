"""Эффекты изображения: локальная сегментация и размытие фона."""

from __future__ import annotations

import importlib

__all__ = [
    "BackgroundBlurWorker",
    "BlurProcessor",
    "BlurSettings",
    "MODEL_FILENAME",
    "PersonSegmenter",
    "SegmentationError",
    "backend_status",
    "blur_available",
    "model_status",
    "verify_model",
]

_EXPORTS = {
    "BackgroundBlurWorker": (".background_blur", "BackgroundBlurWorker"),
    "BlurProcessor": (".background_blur", "BlurProcessor"),
    "BlurSettings": (".background_blur", "BlurSettings"),
    "blur_available": (".background_blur", "blur_available"),
    "MODEL_FILENAME": (".models", "MODEL_FILENAME"),
    "model_status": (".models", "model_status"),
    "verify_model": (".models", "verify_model"),
    "PersonSegmenter": (".segmentation", "PersonSegmenter"),
    "SegmentationError": (".segmentation", "SegmentationError"),
    "backend_status": (".segmentation", "backend_status"),
}


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(name)
    module_name, attribute = _EXPORTS[name]
    value = getattr(importlib.import_module(module_name, __name__), attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted({*globals(), *__all__})
