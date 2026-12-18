"""XDG-пути и общие файловые помощники."""

from __future__ import annotations
from ..i18n import _

import os
import subprocess
from datetime import datetime
from pathlib import Path

APP_DIR = "camera-recorder"


def _xdg_dir(variable: str, fallback: Path) -> Path:
    value = os.environ.get(variable)
    if value:
        path = Path(value).expanduser()
        if path.is_absolute():
            return path
    return fallback


def home() -> Path:
    return Path.home()


def config_dir() -> Path:
    return _xdg_dir("XDG_CONFIG_HOME", home() / ".config") / APP_DIR


def config_path() -> Path:
    return config_dir() / "config.json"


def state_dir() -> Path:
    return _xdg_dir("XDG_STATE_HOME", home() / ".local" / "state") / APP_DIR


def log_dir() -> Path:
    return state_dir() / "logs"


def cache_dir() -> Path:
    return _xdg_dir("XDG_CACHE_HOME", home() / ".cache") / APP_DIR


def project_root() -> Path:
    """Каталог python/ (на уровень выше пакета)."""
    return Path(__file__).resolve().parents[2]


def models_dir() -> Path:
    override = os.environ.get("CAMERA_RECORDER_MODELS")
    if override:
        path = Path(override).expanduser()
        if path.is_absolute():
            return path
    return project_root() / "models"


def vendor_dirs() -> list[Path]:
    """Каталоги с локально упакованными Python-зависимостями размытия."""
    candidates: list[Path] = []
    override = os.environ.get("CAMERA_RECORDER_VENDOR", "")
    for item in override.split(os.pathsep):
        if item:
            candidates.append(Path(item).expanduser())
    candidates.append(project_root() / "vendor")
    candidates.append(project_root() / ".blur-deps")
    result: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        key = str(resolved)
        if key in seen:
            continue
        seen.add(key)
        if resolved.is_dir():
            result.append(resolved)
    return result


def ensure_vendor_path() -> list[Path]:
    """Добавляет найденные каталоги зависимостей в начало sys.path."""
    import sys

    added: list[Path] = []
    for directory in reversed(vendor_dirs()):
        key = str(directory)
        if key not in sys.path:
            sys.path.insert(0, key)
            added.append(directory)
    return added


def xdg_videos_dir() -> Path | None:
    """Каталог XDG Videos; в Flatpak он указывает на доступный host-каталог."""
    override = os.environ.get("XDG_VIDEOS_DIR")
    if override:
        path = Path(override).expanduser()
        if path.is_absolute():
            return path
    try:
        result = subprocess.run(
            ["xdg-user-dir", "VIDEOS"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        result = None
    if result is not None and result.returncode == 0:
        text = result.stdout.strip()
        if text:
            path = Path(text).expanduser()
            if path.is_absolute() and str(path) != str(home()):
                return path
    return None


def default_output_dir() -> Path:
    videos = xdg_videos_dir()
    if videos is not None and videos.is_dir():
        return videos
    for name in ("Videos", _('Видео')):
        candidate = home() / name
        if candidate.is_dir():
            return candidate
    return home()


def timestamp_for_filename(moment: datetime | None = None) -> str:
    return (moment or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")


def recording_file_name(moment: datetime | None = None, extension: str = "mp4") -> str:
    suffix = extension.lstrip(".") or "mp4"
    return f"camera-recorder-{timestamp_for_filename(moment)}.{suffix}"


def unique_path(directory: Path, file_name: str) -> Path:
    candidate = directory / file_name
    if not candidate.exists():
        return candidate
    path = Path(file_name)
    stem = path.stem if path.suffix else file_name
    suffix = path.suffix or ".mp4"
    for index in range(2, 1000):
        candidate = directory / f"{stem}-{index}{suffix}"
        if not candidate.exists():
            return candidate
    return directory / f"{stem}-{os.getpid()}{suffix}"


def part_path_for(final_path: Path) -> Path:
    return final_path.with_name(final_path.name + ".part")


def human_bytes(size: int | float) -> str:
    value = float(size)
    for unit in (_('Б'), _('КиБ'), _('МиБ'), _('ГиБ'), _('ТиБ')):
        if value < 1024.0 or unit == _('ТиБ'):
            return f"{value:.0f} {unit}" if unit == _('Б') else f"{value:.1f} {unit}"
        value /= 1024.0
    return _('{:.1f} ТиБ').format(value)


def free_space_bytes(path: Path) -> int | None:
    try:
        stats = os.statvfs(path)
    except OSError:
        return None
    return stats.f_bavail * stats.f_frsize


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
