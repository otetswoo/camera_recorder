"""Пользовательская конфигурация Camera Recorder (схема v2)."""

from __future__ import annotations
from .i18n import _

import json
import logging
import os
import tempfile
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

from .front_mask import (
    DEFAULT_MASK,
    DEFAULT_MASK_POSITION,
    DEFAULT_MASK_SIZE,
    normalize_mask,
    normalize_mask_position,
    normalize_mask_size,
)
from .i18n import normalize_language
from .utils.paths import config_path, default_output_dir
from .video.profiles import (
    PROFILE_ORDER,
    PROFILE_STANDARD,
    normalize_profile,
    profile_spec,
)

log = logging.getLogger(__name__)

SCHEMA_VERSION = 2
MIN_BITRATE_KBPS = 100
MAX_BITRATE_KBPS = 20_000
MIN_AUDIO_BITRATE_KBPS = 32
MAX_AUDIO_BITRATE_KBPS = 512
CONTAINERS = ("mp4", "mkv", "webm")
MIN_MINIMAL_WINDOW_PERCENT = 5
MAX_MINIMAL_WINDOW_PERCENT = 100
DEFAULT_MINIMAL_WINDOW_PERCENT = 40
THEMES = ("auto", "light", "dark")
VIDEO_CODECS = ("auto", "h264", "hevc", "vp9", "av1")
AUDIO_CODECS = ("aac", "opus")


@dataclass
class StoredProfile:
    kind: str = PROFILE_STANDARD
    width: int = 1280
    height: int = 720
    fps: int = 25
    mjpeg: bool = False
    bitrate_kbps: int = 1200
    format: str = ""
    manual: bool = False

    def __post_init__(self) -> None:
        self.kind = normalize_profile(self.kind)
        code = str(self.format or "").strip().upper() or ("MJPG" if self.mjpeg else "YUYV")
        if code in ("JPEG", "MJPG"):
            code = "MJPG"
        if code == "YUY2":
            code = "YUYV"
        self.format = code
        self.mjpeg = code == "MJPG"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoredProfile":
        mjpeg = bool(data.get("mjpeg", False))
        code = str(data.get("format") or ("MJPG" if mjpeg else "YUYV"))
        return cls(
            kind=normalize_profile(data.get("kind")),
            width=_int(data.get("width"), 1280),
            height=_int(data.get("height"), 720),
            fps=_int(data.get("fps"), 25),
            mjpeg=mjpeg,
            bitrate_kbps=_int(data.get("bitrate-kbps", data.get("bitrate_kbps")), 1200),
            format=code,
            manual=bool(data.get("manual", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "format": self.format,
            "mjpeg": self.mjpeg,
            "bitrate-kbps": self.bitrate_kbps,
            "manual": self.manual,
        }


@dataclass
class StoredFocus:
    auto: bool = True
    absolute: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoredFocus":
        absolute = data.get("absolute")
        try:
            parsed = int(absolute) if absolute is not None else None
        except (TypeError, ValueError):
            parsed = None
        return cls(auto=bool(data.get("auto", True)), absolute=parsed)

    def to_dict(self) -> dict[str, Any]:
        return {"auto": self.auto, "absolute": self.absolute}


@dataclass
class StoredEffects:
    blur_enabled: bool = False
    blur_strength: int = 50
    blur_quality: str = "balanced"
    blur_softness: int = 50

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoredEffects":
        return cls(
            blur_enabled=bool(data.get("blur-enabled", False)),
            blur_strength=_int(data.get("blur-strength"), 50),
            blur_quality=str(data.get("blur-quality", "balanced")),
            blur_softness=_int(data.get("blur-softness"), 50),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "blur-enabled": self.blur_enabled,
            "blur-strength": self.blur_strength,
            "blur-quality": self.blur_quality,
            "blur-softness": self.blur_softness,
        }


@dataclass
class Config:
    schema_version: int = SCHEMA_VERSION
    language: str = "auto"
    theme: str = "auto"
    camera: str | None = None
    profile: str = PROFILE_STANDARD
    profile_modified: bool = False
    width: int = 1280
    height: int = 720
    fps: int = 25
    format: str = "YUYV"
    bitrate_kbps: int = 1200
    encoder: str = "auto"
    video_codec: str = "auto"
    container: str = "mp4"
    audio_enabled: bool = False
    audio_device: str | None = None
    audio_codec: str = "aac"
    audio_bitrate_kbps: int = 128
    mic_gain: int = 100
    blur_enabled: bool = False
    blur_strength: int = 50
    blur_quality: str = "balanced"
    blur_softness: int = 50
    show_stream_info: bool = False
    stream_info_width: int = 320
    stream_info_height: int = 260
    minimal_mode: bool = False
    minimal_window_percent: int = DEFAULT_MINIMAL_WINDOW_PERCENT
    dual_camera_enabled: bool = False
    dual_primary_camera: str | None = None
    dual_front_camera: str | None = None
    front_mask: str = DEFAULT_MASK
    front_mask_position: str = DEFAULT_MASK_POSITION
    front_mask_size: int = DEFAULT_MASK_SIZE
    screencast_output_width: int | None = None
    screencast_output_height: int | None = None
    screencast_output_fps: int | None = None
    screencast_camera_width: int | None = None
    screencast_camera_height: int | None = None
    screencast_camera_fps: int | None = None
    screencast_camera_enabled: bool = True
    screencast_gif_export: bool = False
    screencast_gif_fps: int = 12
    screencast_countdown_seconds: int = 3
    screen_restore_token: str | None = None
    output_dir: str = field(default_factory=lambda: str(default_output_dir()))
    window_width: int = 1100
    window_height: int = 720
    camera_profiles: dict[str, StoredProfile] = field(default_factory=dict)
    mode_profiles: dict[str, StoredProfile] = field(default_factory=dict)
    focus: dict[str, StoredFocus] = field(default_factory=dict)
    camera_effects: dict[str, StoredEffects] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict, repr=False)

    def normalize(self) -> None:
        self.language = normalize_language(self.language)
        self.theme = normalize_theme(self.theme)
        self.profile = normalize_profile(self.profile)
        self.width = _clamp(self.width, 160, 7680)
        self.height = _clamp(self.height, 120, 4320)
        self.fps = _clamp(self.fps, 1, 120)
        self.bitrate_kbps = _clamp(self.bitrate_kbps, MIN_BITRATE_KBPS, MAX_BITRATE_KBPS)
        self.audio_bitrate_kbps = _clamp(
            self.audio_bitrate_kbps, MIN_AUDIO_BITRATE_KBPS, MAX_AUDIO_BITRATE_KBPS
        )
        self.mic_gain = _clamp(self.mic_gain, 0, 200)
        self.blur_strength = _clamp(self.blur_strength, 0, 100)
        self.blur_softness = _clamp(self.blur_softness, 0, 100)
        self.stream_info_width = _clamp(self.stream_info_width, 240, 900)
        self.stream_info_height = _clamp(self.stream_info_height, 180, 900)
        self.window_width = max(200, _int(self.window_width, 1100))
        self.window_height = max(150, _int(self.window_height, 720))
        self.minimal_window_percent = _clamp(
            _int(self.minimal_window_percent, DEFAULT_MINIMAL_WINDOW_PERCENT),
            MIN_MINIMAL_WINDOW_PERCENT,
            MAX_MINIMAL_WINDOW_PERCENT,
        )
        self.dual_primary_camera = _optional_str(self.dual_primary_camera)
        self.dual_front_camera = _optional_str(self.dual_front_camera)
        self.front_mask = normalize_mask(self.front_mask)
        self.front_mask_position = normalize_mask_position(self.front_mask_position)
        self.front_mask_size = normalize_mask_size(self.front_mask_size)
        for prefix in ("screencast_output", "screencast_camera"):
            width = _optional_int(getattr(self, f"{prefix}_width"))
            height = _optional_int(getattr(self, f"{prefix}_height"))
            if width is not None and height is not None and width >= 160 and height >= 120:
                setattr(self, f"{prefix}_width", _clamp(width, 160, 7680))
                setattr(self, f"{prefix}_height", _clamp(height, 120, 4320))
            else:
                setattr(self, f"{prefix}_width", None)
                setattr(self, f"{prefix}_height", None)
        for field in ("screencast_output_fps", "screencast_camera_fps"):
            value = _optional_int(getattr(self, field))
            setattr(self, field, _clamp(value, 1, 120) if value is not None else None)
        self.screencast_gif_fps = _clamp(_int(self.screencast_gif_fps, 12), 5, 30)
        self.screencast_countdown_seconds = _clamp(
            _int(self.screencast_countdown_seconds, 3), 0, 10
        )
        self.screen_restore_token = _optional_str(self.screen_restore_token)
        if self.blur_quality not in ("high", "balanced", "performance"):
            self.blur_quality = "balanced"
        if self.container not in CONTAINERS:
            self.container = "mp4"
        if self.video_codec not in VIDEO_CODECS:
            self.video_codec = "auto"
        if self.audio_codec not in AUDIO_CODECS:
            self.audio_codec = "aac"
        code = str(self.format or "").strip().upper()
        if code in ("JPEG", "MJPG"):
            code = "MJPG"
        elif code == "YUY2":
            code = "YUYV"
        self.format = code or "YUYV"
        if self.profile not in PROFILE_ORDER:
            self.profile = PROFILE_STANDARD
        if not self.encoder or not str(self.encoder).strip():
            self.encoder = "auto"
        if not self.audio_device:
            self.audio_device = None
        try:
            Path(self.output_dir).expanduser()
        except TypeError:
            self.output_dir = str(default_output_dir())
        for camera_id, stored in list(self.camera_profiles.items()):
            if not isinstance(stored, StoredProfile):
                self.camera_profiles.pop(camera_id, None)
                continue
            stored.kind = normalize_profile(stored.kind)
            stored.width = _clamp(stored.width, 160, 7680)
            stored.height = _clamp(stored.height, 120, 4320)
            stored.fps = _clamp(stored.fps, 1, 120)
            stored.bitrate_kbps = _clamp(stored.bitrate_kbps, MIN_BITRATE_KBPS, MAX_BITRATE_KBPS)
        for camera_id, effects in list(self.camera_effects.items()):
            if not isinstance(effects, StoredEffects):
                self.camera_effects.pop(camera_id, None)
                continue
            effects.blur_strength = _clamp(effects.blur_strength, 0, 100)
            effects.blur_softness = _clamp(effects.blur_softness, 0, 100)
            if effects.blur_quality not in ("high", "balanced", "performance"):
                effects.blur_quality = "balanced"
        for mode_key, stored in list(self.mode_profiles.items()):
            if not isinstance(stored, StoredProfile):
                self.mode_profiles.pop(mode_key, None)
                continue
            stored.kind = normalize_profile(stored.kind)
            stored.width = _clamp(stored.width, 160, 7680)
            stored.height = _clamp(stored.height, 120, 4320)
            stored.fps = _clamp(stored.fps, 1, 120)
            stored.bitrate_kbps = _clamp(stored.bitrate_kbps, MIN_BITRATE_KBPS, MAX_BITRATE_KBPS)

    def profile_for(self, camera_id: str) -> StoredProfile | None:
        return self.camera_profiles.get(camera_id)

    def mode_profile_for(self, mode_key: str) -> StoredProfile | None:
        return self.mode_profiles.get(mode_key)

    def focus_for(self, camera_id: str) -> StoredFocus | None:
        return self.focus.get(camera_id)

    def effects_for(self, camera_id: str) -> StoredEffects | None:
        return self.camera_effects.get(camera_id)

    def defaults_for_profile(self, kind: str) -> None:
        """Сбрасывает ручные изменения встроенного профиля к его стандарту."""
        self.profile = normalize_profile(kind)
        spec = profile_spec(self.profile)
        self.width = spec.target_width or 640
        self.height = spec.target_height or 360
        self.fps = spec.target_fps
        self.bitrate_kbps = spec.bitrate_kbps
        self.format = "YUYV"
        self.profile_modified = False

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "schema-version": SCHEMA_VERSION,
            "language": self.language,
            "theme": self.theme,
            "camera": self.camera,
            "profile": self.profile,
            "profile-modified": self.profile_modified,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "format": self.format,
            "bitrate-kbps": self.bitrate_kbps,
            "encoder": self.encoder,
            "video-codec": self.video_codec,
            "container": self.container,
            "audio-enabled": self.audio_enabled,
            "audio-device": self.audio_device,
            "audio-codec": self.audio_codec,
            "audio-bitrate-kbps": self.audio_bitrate_kbps,
            "mic-gain": self.mic_gain,
            "blur-enabled": self.blur_enabled,
            "blur-strength": self.blur_strength,
            "blur-quality": self.blur_quality,
            "blur-softness": self.blur_softness,
            "show-stream-info": self.show_stream_info,
            "stream-info-width": self.stream_info_width,
            "stream-info-height": self.stream_info_height,
            "minimal-mode": self.minimal_mode,
            "minimal-window-percent": self.minimal_window_percent,
            "dual-camera-enabled": self.dual_camera_enabled,
            "dual-primary-camera": self.dual_primary_camera,
            "dual-front-camera": self.dual_front_camera,
            "front-mask": self.front_mask,
            "front-mask-position": self.front_mask_position,
            "front-mask-size": self.front_mask_size,
            "screencast-output-width": self.screencast_output_width,
            "screencast-output-height": self.screencast_output_height,
            "screencast-output-fps": self.screencast_output_fps,
            "screencast-camera-width": self.screencast_camera_width,
            "screencast-camera-height": self.screencast_camera_height,
            "screencast-camera-fps": self.screencast_camera_fps,
            "screencast-camera-enabled": self.screencast_camera_enabled,
            "screencast-gif-export": self.screencast_gif_export,
            "screencast-gif-fps": self.screencast_gif_fps,
            "screencast-countdown-seconds": self.screencast_countdown_seconds,
            "screen-restore-token": self.screen_restore_token,
            "output-dir": self.output_dir,
            "window-width": self.window_width,
            "window-height": self.window_height,
            "camera-profiles": {key: value.to_dict() for key, value in self.camera_profiles.items()},
            "mode-profiles": {key: value.to_dict() for key, value in self.mode_profiles.items()},
            "focus": {key: value.to_dict() for key, value in self.focus.items()},
            "camera-effects": {
                key: value.to_dict() for key, value in self.camera_effects.items()
            },
        }
        for key, value in self.extra.items():
            data.setdefault(key, value)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        known = {item.name for item in fields(cls)} - {"extra"}
        legacy_aliases = {"schema-version", "bitrate_kbps", "audio_enabled", "audio_device",
                          "mic_gain", "camera_profiles", "window_width", "window_height",
                          "camera-effects", "camera_effects", "focus", "screen-restore-token"}
        extra = {
            key: value
            for key, value in data.items()
            if key not in known and key not in legacy_aliases
        }
        raw_version = _int(data.get("schema-version"), 0)
        raw_format = data.get("format")
        if raw_format is None:
            raw_format = "MJPG" if bool(data.get("mjpeg", False)) else "YUYV"
        config = cls(
            schema_version=raw_version,
            language=normalize_language(data.get("language", data.get("language-code", "auto"))),
            theme=normalize_theme(data.get("theme", data.get("appearance", "auto"))),
            camera=_optional_str(data.get("camera")),
            profile=normalize_profile(data.get("profile")),
            profile_modified=bool(data.get("profile-modified", False)),
            width=_int(data.get("width"), 1280),
            height=_int(data.get("height"), 720),
            fps=_int(data.get("fps"), 25),
            format=str(raw_format),
            bitrate_kbps=_int(data.get("bitrate-kbps", data.get("bitrate_kbps")), 1200),
            encoder=str(data.get("encoder", "auto")),
            video_codec=str(data.get("video-codec", "auto")),
            container=str(data.get("container", "mp4")),
            audio_enabled=bool(data.get("audio-enabled", data.get("audio_enabled", False))),
            audio_device=_optional_str(data.get("audio-device", data.get("audio_device"))),
            audio_codec=str(data.get("audio-codec", "aac")),
            audio_bitrate_kbps=_int(
                data.get("audio-bitrate-kbps", data.get("audio_bitrate_kbps")), 128
            ),
            mic_gain=_int(data.get("mic-gain", data.get("mic_gain")), 100),
            blur_enabled=bool(data.get("blur-enabled", False)),
            blur_strength=_int(data.get("blur-strength"), 50),
            blur_quality=str(data.get("blur-quality", "balanced")),
            blur_softness=_int(data.get("blur-softness"), 50),
            show_stream_info=bool(data.get("show-stream-info", False)),
            stream_info_width=_int(data.get("stream-info-width"), 320),
            stream_info_height=_int(data.get("stream-info-height"), 260),
            minimal_mode=bool(data.get("minimal-mode", False)),
            minimal_window_percent=_int(
                data.get("minimal-window-percent"), DEFAULT_MINIMAL_WINDOW_PERCENT
            ),
            dual_camera_enabled=bool(data.get("dual-camera-enabled", False)),
            dual_primary_camera=_optional_str(data.get("dual-primary-camera")),
            dual_front_camera=_optional_str(data.get("dual-front-camera")),
            front_mask=str(data.get("front-mask", DEFAULT_MASK)),
            front_mask_position=str(
                data.get("front-mask-position", DEFAULT_MASK_POSITION)
            ),
            front_mask_size=_int(
                data.get("front-mask-size", data.get("front_mask_size")),
                DEFAULT_MASK_SIZE,
            ),
            screencast_output_width=_optional_int(
                data.get("screencast-output-width", data.get("screencast_output_width"))
            ),
            screencast_output_height=_optional_int(
                data.get("screencast-output-height", data.get("screencast_output_height"))
            ),
            screencast_output_fps=_optional_int(
                data.get("screencast-output-fps", data.get("screencast_output_fps"))
            ),
            screencast_camera_width=_optional_int(
                data.get("screencast-camera-width", data.get("screencast_camera_width"))
            ),
            screencast_camera_height=_optional_int(
                data.get("screencast-camera-height", data.get("screencast_camera_height"))
            ),
            screencast_camera_fps=_optional_int(
                data.get("screencast-camera-fps", data.get("screencast_camera_fps"))
            ),
            screencast_camera_enabled=bool(
                data.get("screencast-camera-enabled", data.get("screencast_camera_enabled", True))
            ),
            screencast_gif_export=bool(
                data.get("screencast-gif-export", data.get("screencast_gif_export", False))
            ),
            screencast_gif_fps=_int(
                data.get("screencast-gif-fps", data.get("screencast_gif_fps")), 12
            ),
            screencast_countdown_seconds=_int(
                data.get(
                    "screencast-countdown-seconds",
                    data.get("screencast_countdown_seconds"),
                ),
                3,
            ),
            screen_restore_token=_optional_str(
                data.get("screen-restore-token", data.get("screen_restore_token"))
            ),
            output_dir=str(data.get("output-dir") or data.get("output_dir") or default_output_dir()),
            window_width=_int(data.get("window-width"), 1100),
            window_height=_int(data.get("window-height"), 720),
            extra=extra,
        )
        profiles = data.get("camera-profiles") or data.get("camera_profiles") or {}
        if isinstance(profiles, dict):
            for key, value in profiles.items():
                if isinstance(value, dict):
                    stored = StoredProfile.from_dict(value)
                    if raw_version < 2:
                        stored.manual = True
                    config.camera_profiles[str(key)] = stored
        mode_profiles = data.get("mode-profiles") or data.get("mode_profiles") or {}
        if isinstance(mode_profiles, dict):
            for key, value in mode_profiles.items():
                if isinstance(value, dict):
                    config.mode_profiles[str(key)] = StoredProfile.from_dict(value)
        focus = data.get("focus") or {}
        if isinstance(focus, dict):
            for key, value in focus.items():
                if isinstance(value, dict):
                    config.focus[str(key)] = StoredFocus.from_dict(value)
        effects = data.get("camera-effects") or data.get("camera_effects") or {}
        if isinstance(effects, dict):
            for key, value in effects.items():
                if isinstance(value, dict):
                    config.camera_effects[str(key)] = StoredEffects.from_dict(value)
        config._migrate(raw_version)
        config.normalize()
        return config

    def _migrate(self, raw_version: int) -> None:
        if raw_version <= SCHEMA_VERSION:
            self.schema_version = SCHEMA_VERSION
        else:
            log.warning(
                "конфигурация новее приложения (версия %s), неизвестные поля сохранены",
                self.schema_version,
            )
        if raw_version < 2:
            for stored in self.camera_profiles.values():
                stored.manual = True
            log.info("конфигурация обновлена до версии %s", SCHEMA_VERSION)

    def save(self, path: Path | None = None) -> None:
        target = path or config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n"
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=target.name + ".", suffix=".tmp", dir=str(target.parent)
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
            try:
                directory_fd = os.open(target.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    @classmethod
    def load(cls, path: Path | None = None) -> tuple["Config", str | None]:
        target = path or config_path()
        try:
            text = target.read_text(encoding="utf-8")
        except FileNotFoundError:
            return cls(), None
        except OSError as error:
            log.warning("не удалось прочитать настройки %s: %s", target, error)
            return cls(), _('Файл настроек недоступен ({}). Использованы значения по умолчанию.').format(error)
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            log.warning("файл настроек повреждён (%s): %s", target, error)
            return cls(), _('Файл настроек повреждён. Использованы значения по умолчанию.')
        if not isinstance(data, dict):
            return cls(), _('Файл настроек имеет неверный формат. Использованы значения по умолчанию.')
        try:
            return cls.from_dict(data), None
        except (TypeError, ValueError) as error:
            log.warning("не удалось разобрать настройки: %s", error)
            return cls(), _('Файл настроек повреждён. Использованы значения по умолчанию.')

    @classmethod
    def reset(cls, path: Path | None = None) -> "Config":
        config = cls()
        config.save(path)
        return config


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_theme(value: str | None) -> str:
    key = str(value or "").strip().lower()
    return key if key in THEMES else "auto"


def _clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))
