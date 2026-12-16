"""Видео: GStreamer, кодировщики, профили, предпросмотр и запись."""

from __future__ import annotations

import importlib

__all__ = [
    "EncoderInfo",
    "ModePlan",
    "PROFILES",
    "PROFILE_ORDER",
    "PreviewPipeline",
    "Recorder",
    "RecordingError",
    "RecordingOptions",
    "build_plan",
    "detect",
    "plan_mode",
    "select",
    "select_auto",
    "verify_all",
]

_EXPORTS = {
    "EncoderInfo": (".encoders", "EncoderInfo"),
    "detect": (".encoders", "detect"),
    "select": (".encoders", "select"),
    "select_auto": (".encoders", "select_auto"),
    "verify_all": (".encoders", "verify_all"),
    "PreviewPipeline": (".preview", "PreviewPipeline"),
    "ModePlan": (".profiles", "ModePlan"),
    "PROFILES": (".profiles", "PROFILES"),
    "PROFILE_ORDER": (".profiles", "PROFILE_ORDER"),
    "build_plan": (".profiles", "build_plan"),
    "plan_mode": (".profiles", "plan_mode"),
    "Recorder": (".recording", "Recorder"),
    "RecordingError": (".recording", "RecordingError"),
    "RecordingOptions": (".recording", "RecordingOptions"),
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
