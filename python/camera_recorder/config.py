"""Пользовательская конфигурация Camera Recorder."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from .utils.paths import config_path, default_output_dir

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1
MIN_BITRATE_KBPS = 100
MAX_BITRATE_KBPS = 20_000


@dataclass
class StoredProfile:
    kind: str = "balanced"
    width: int = 1280
    height: int = 720
    fps: int = 25
    mjpeg: bool = False
    bitrate_kbps: int = 1000

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoredProfile":
        return cls(
            kind=str(data.get("kind", "balanced")),
            width=_int(data.get("width"), 1280),
            height=_int(data.get("height"), 720),
            fps=_int(data.get("fps"), 25),
            mjpeg=bool(data.get("mjpeg", False)),
            bitrate_kbps=_int(data.get("bitrate-kbps", data.get("bitrate_kbps")), 1000),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "mjpeg": self.mjpeg,
            "bitrate-kbps": self.bitrate_kbps,
        }


@dataclass
class StoredFocus:
    auto: bool = True
    absolute: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoredFocus":
        absolute = data.get("absolute")
        return cls(
            auto=bool(data.get("auto", True)),
            absolute=int(absolute) if absolute is not None else None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {"auto": self.auto, "absolute": self.absolute}


@dataclass
class Config:
    schema_version: int = SCHEMA_VERSION
    camera: str | None = None
    profile: str = "balanced"
    width: int = 1280
    height: int = 720
    fps: int = 25
    mjpeg: bool = False
    bitrate_kbps: int = 1000
    encoder: str = "auto"
    audio_enabled: bool = False
    audio_device: str | None = None
    mic_gain: int = 100
    blur_enabled: bool = False
    blur_strength: int = 50
    blur_quality: str = "balanced"
    blur_softness: int = 50
    minimal_mode: bool = False
    output_dir: str = field(default_factory=lambda: str(default_output_dir()))
    window_width: int = 1100
    window_height: int = 720
    camera_profiles: dict[str, StoredProfile] = field(default_factory=dict)
    focus: dict[str, StoredFocus] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def normalize(self) -> None:
        self.width = _clamp(self.width, 160, 4096)
        self.height = _clamp(self.height, 120, 2160)
        self.fps = _clamp(self.fps, 1, 120)
        self.bitrate_kbps = _clamp(self.bitrate_kbps, MIN_BITRATE_KBPS, MAX_BITRATE_KBPS)
        self.mic_gain = _clamp(self.mic_gain, 0, 200)
        self.blur_strength = _clamp(self.blur_strength, 0, 100)
        self.blur_softness = _clamp(self.blur_softness, 0, 100)
        self.window_width = max(640, _int(self.window_width, 1100))
        self.window_height = max(420, _int(self.window_height, 720))
        if self.blur_quality not in ("high", "balanced", "performance"):
            self.blur_quality = "balanced"
        if not self.profile:
            self.profile = "balanced"
        if not self.encoder or not str(self.encoder).strip():
            self.encoder = "auto"
        if not self.audio_device:
            self.audio_device = None
        try:
            Path(self.output_dir).expanduser()
        except TypeError:
            self.output_dir = str(default_output_dir())

    def profile_for(self, camera_id: str) -> StoredProfile | None:
        return self.camera_profiles.get(camera_id)

    def focus_for(self, camera_id: str) -> StoredFocus | None:
        return self.focus.get(camera_id)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema-version": SCHEMA_VERSION,
            "camera": self.camera,
            "profile": self.profile,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "mjpeg": self.mjpeg,
            "bitrate-kbps": self.bitrate_kbps,
            "encoder": self.encoder,
            "audio-enabled": self.audio_enabled,
            "audio-device": self.audio_device,
            "mic-gain": self.mic_gain,
            "blur-enabled": self.blur_enabled,
            "blur-strength": self.blur_strength,
            "blur-quality": self.blur_quality,
            "blur-softness": self.blur_softness,
            "minimal-mode": self.minimal_mode,
            "output-dir": self.output_dir,
            "window-width": self.window_width,
            "window-height": self.window_height,
            "camera-profiles": {key: value.to_dict() for key, value in self.camera_profiles.items()},
            "focus": {key: value.to_dict() for key, value in self.focus.items()},
        }
        for key, value in self.extra.items():
            data.setdefault(key, value)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        known = {item.name for item in fields(cls)} - {"extra"}
        extra = {key: value for key, value in data.items() if key not in known and key != "schema-version"}
        config = cls(
            schema_version=_int(data.get("schema-version"), 0),
            camera=_optional_str(data.get("camera")),
            profile=str(data.get("profile", "balanced")),
            width=_int(data.get("width"), 1280),
            height=_int(data.get("height"), 720),
            fps=_int(data.get("fps"), 25),
            mjpeg=bool(data.get("mjpeg", False)),
            bitrate_kbps=_int(data.get("bitrate-kbps", data.get("bitrate_kbps")), 1000),
            encoder=str(data.get("encoder", "auto")),
            audio_enabled=bool(data.get("audio-enabled", data.get("audio_enabled", False))),
            audio_device=_optional_str(data.get("audio-device", data.get("audio_device"))),
            mic_gain=_int(data.get("mic-gain", data.get("mic_gain")), 100),
            blur_enabled=bool(data.get("blur-enabled", False)),
            blur_strength=_int(data.get("blur-strength"), 50),
            blur_quality=str(data.get("blur-quality", "balanced")),
            blur_softness=_int(data.get("blur-softness"), 50),
            minimal_mode=bool(data.get("minimal-mode", False)),
            output_dir=str(data.get("output-dir") or data.get("output_dir") or default_output_dir()),
            window_width=_int(data.get("window-width"), 1100),
            window_height=_int(data.get("window-height"), 720),
            extra=extra,
        )
        profiles = data.get("camera-profiles") or data.get("camera_profiles") or {}
        if isinstance(profiles, dict):
            for key, value in profiles.items():
                if isinstance(value, dict):
                    config.camera_profiles[str(key)] = StoredProfile.from_dict(value)
        focus = data.get("focus") or {}
        if isinstance(focus, dict):
            for key, value in focus.items():
                if isinstance(value, dict):
                    config.focus[str(key)] = StoredFocus.from_dict(value)
        config._migrate()
        config.normalize()
        return config

    def _migrate(self) -> None:
        if self.schema_version <= SCHEMA_VERSION:
            self.schema_version = SCHEMA_VERSION
        else:
            log.warning(
                "конфигурация новее приложения (версия %s), неизвестные поля сохранены",
                self.schema_version,
            )
        # v0: поля без версии и с подчёркиваниями уже прочитаны в from_dict.
        if self.schema_version == 0:
            self.schema_version = 1

    def save(self, path: Path | None = None) -> None:
        target = path or config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n"
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        os.replace(temporary, target)

    @classmethod
    def load(cls, path: Path | None = None) -> tuple["Config", str | None]:
        target = path or config_path()
        try:
            text = target.read_text(encoding="utf-8")
        except FileNotFoundError:
            return cls(), None
        except OSError as error:
            log.warning("не удалось прочитать настройки %s: %s", target, error)
            return cls(), f"Файл настроек недоступен ({error}). Использованы значения по умолчанию."
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            log.warning("файл настроек повреждён (%s): %s", target, error)
            return cls(), "Файл настроек повреждён. Использованы значения по умолчанию."
        if not isinstance(data, dict):
            return cls(), "Файл настроек имеет неверный формат. Использованы значения по умолчанию."
        try:
            return cls.from_dict(data), None
        except (TypeError, ValueError) as error:
            log.warning("не удалось разобрать настройки: %s", error)
            return cls(), "Файл настроек повреждён. Использованы значения по умолчанию."


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))
