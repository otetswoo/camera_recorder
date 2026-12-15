"""Аудио: обнаружение источников и запись AAC."""

from .devices import AudioDevice
from .discovery import discover_audio, probe_audio
from .recording import AudioBranch, build_audio_branch

__all__ = ["AudioBranch", "AudioDevice", "build_audio_branch", "discover_audio", "probe_audio"]
