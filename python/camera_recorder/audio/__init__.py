"""Аудио: обнаружение источников и запись AAC."""

from __future__ import annotations

import importlib

__all__ = ["AudioBranch", "AudioDevice", "build_audio_branch", "discover_audio", "probe_audio"]

_EXPORTS = {
    "AudioDevice": (".devices", "AudioDevice"),
    "discover_audio": (".discovery", "discover_audio"),
    "probe_audio": (".discovery", "probe_audio"),
    "AudioBranch": (".recording", "AudioBranch"),
    "build_audio_branch": (".recording", "build_audio_branch"),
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
