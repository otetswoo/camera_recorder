"""Диагностика окружения и консольные проверки."""

from __future__ import annotations
from .i18n import _

import importlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__
from .audio.discovery import discover_audio
from .camera.discovery import discover_cameras
from .compat import display_backend, system_info, version_strings
from .utils.paths import default_output_dir, ensure_dir, human_bytes, log_dir, recording_file_name, unique_path

log = logging.getLogger(__name__)

ELEMENTS = (
    "gtk4paintablesink",
    "v4l2src",
    "videotestsrc",
    "jpegdec",
    "videoconvert",
    "videorate",
    "tee",
    "queue",
    "capsfilter",
    "appsink",
    "appsrc",
    "vah265enc",
    "x265enc",
    "nvh265enc",
    "v4l2h265enc",
    "msdkh265enc",
    "vah264enc",
    "x264enc",
    "nvh264enc",
    "v4l2h264enc",
    "openh264enc",
    "vp9enc",
    "aomenc",
    "svtav1enc",
    "rav1enc",
    "h265parse",
    "h264parse",
    "vp9parse",
    "av1parse",
    "mp4mux",
    "matroskamux",
    "webmmux",
    "filesink",
    "fakesink",
    "pulsesrc",
    "alsasrc",
    "audioconvert",
    "audioresample",
    "volume",
    "level",
    "avenc_aac",
    "voaacenc",
    "faac",
    "aacparse",
    "opusenc",
    "avenc_opus",
    "opusparse",
)

REQUIRED_ELEMENTS = (
    "v4l2src",
    "videoconvert",
    "capsfilter",
    "tee",
    "queue",
    "mp4mux",
    "filesink",
    "audioconvert",
    "audioresample",
)

HEVC_ENCODERS = ("vah265enc", "nvh265enc", "v4l2h265enc", "msdkh265enc", "x265enc")
H264_ENCODERS = ("vah264enc", "nvh264enc", "v4l2h264enc", "x264enc", "openh264enc")
AAC_ENCODERS = ("avenc_aac", "voaacenc", "faac")
VP9_ENCODERS = ("vp9enc", "v4l2vp9enc", "vaapivp9enc")
AV1_ENCODERS = ("aomenc", "svtav1enc", "rav1enc", "av1enc")
OPUS_ENCODERS = ("opusenc", "avenc_opus")


def _status(level: str, message: str) -> dict[str, str]:
    return {"status": level, "message": message}


def _gstreamer_state():
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
    except Exception as error:  # noqa: BLE001
        return None, str(error)
    try:
        if not Gst.is_initialized():
            Gst.init(None)
    except Exception as error:  # noqa: BLE001
        return None, str(error)
    return Gst, None


def _element_presence() -> dict[str, bool]:
    gst, _error = _gstreamer_state()
    if gst is None:
        return {}
    result: dict[str, bool] = {}
    for name in ELEMENTS:
        try:
            result[name] = gst.ElementFactory.find(name) is not None
        except Exception:  # noqa: BLE001
            result[name] = False
    return result


def _gstreamer_info(elements: dict[str, bool]) -> dict:
    gst, error = _gstreamer_state()
    info: dict = {
        "status": "OK",
        "message": "",
        "version": None,
        "gst_inspect": shutil.which("gst-inspect-1.0"),
        "elements": elements,
        "missing": [name for name, present in elements.items() if not present],
        "required_missing": [name for name in REQUIRED_ELEMENTS if not elements.get(name, False)],
        "hevc": {"available": False, "encoders": [], "parser": bool(elements.get("h265parse"))},
        "h264": {"available": False, "encoders": [], "parser": bool(elements.get("h264parse"))},
        "aac": {"available": False, "encoders": [], "parser": bool(elements.get("aacparse"))},
        "vp9": {"available": False, "encoders": [], "parser": bool(elements.get("vp9parse"))},
        "av1": {"available": False, "encoders": [], "parser": bool(elements.get("av1parse"))},
        "opus": {"available": False, "encoders": [], "parser": bool(elements.get("opusparse"))},
        "muxers": {
            "mp4": bool(elements.get("mp4mux")),
            "mkv": bool(elements.get("matroskamux")),
            "webm": bool(elements.get("webmmux")),
        },
        "mp4mux": bool(elements.get("mp4mux")),
        "gstapp": False,
    }
    if gst is None:
        info["status"] = "ERROR"
        info["message"] = _('GStreamer/PyGObject недоступны: {}').format(error)
        return info
    try:
        info["version"] = ".".join(str(part) for part in gst.version())
    except Exception:  # noqa: BLE001
        info["version"] = "unknown"
    try:
        gi = importlib.import_module("gi")
        gi.require_version("GstApp", "1.0")
        importlib.import_module("gi.repository.GstApp")
        info["gstapp"] = True
    except Exception as error:  # noqa: BLE001
        info["gstapp_error"] = str(error)
    for key, candidates, parser in (
        ("hevc", HEVC_ENCODERS, "h265parse"),
        ("h264", H264_ENCODERS, "h264parse"),
        ("aac", AAC_ENCODERS, "aacparse"),
        ("vp9", VP9_ENCODERS, "vp9parse"),
        ("av1", AV1_ENCODERS, "av1parse"),
        ("opus", OPUS_ENCODERS, "opusparse"),
    ):
        encoders = [name for name in candidates if elements.get(name, False)]
        info[key]["encoders"] = encoders
        info[key]["parser"] = bool(elements.get(parser, False))
        info[key]["available"] = bool(encoders and elements.get(parser, False))
    info["containers"] = {
        "mp4": bool(info["muxers"]["mp4"]),
        "mkv": bool(info["muxers"]["mkv"]),
        "webm": bool(info["muxers"]["webm"]),
        "webm_vp9": bool(info["muxers"]["webm"] and info["vp9"]["available"]),
        "mp4_h264": bool(info["muxers"]["mp4"] and info["h264"]["available"]),
        "mp4_hevc": bool(info["muxers"]["mp4"] and info["hevc"]["available"]),
    }
    missing_required = info["required_missing"]
    if not info["gstapp"]:
        info["status"] = "ERROR"
        info["message"] = _('Недоступен GstApp-1.0 (установите libgst-plugins1.0-gir в ALT или gir1.2-gst-plugins-base-1.0 в Debian/Ubuntu)')
    elif missing_required:
        info["status"] = "ERROR"
        info["message"] = _('Не хватает обязательных элементов: ') + ", ".join(missing_required)
    elif not info["mp4mux"] or not info["hevc"]["available"] and not info["h264"]["available"]:
        info["status"] = "WARNING"
        info["message"] = _('Нет доступного видеокодека или MP4 muxer')
    elif not info["h264"]["available"]:
        info["status"] = "WARNING"
        info["message"] = _('H.264 недоступен')
    elif not info["aac"]["available"]:
        info["status"] = "WARNING"
        info["message"] = _('AAC-кодировщик недоступен')
    else:
        extras = []
        if info["hevc"]["available"]:
            extras.append("H.265/HEVC")
        if info["vp9"]["available"] and info["muxers"]["webm"]:
            extras.append("VP9/WebM")
        if info["av1"]["available"]:
            extras.append("AV1")
        if info["opus"]["available"]:
            extras.append("Opus")
        tail = ", ".join(extras) if extras else _('только H.264/AAC')
        info["message"] = _('GStreamer, MP4, H.264 и AAC доступны; дополнительно: {}').format(tail)
    return info


def _graphics_info() -> dict:
    versions = version_strings()
    info: dict = {
        "status": "OK",
        "message": "",
        "pygobject": versions.get("pygobject"),
        "gtk": versions.get("gtk"),
        "gdk": versions.get("gdk"),
        "gdk_backend": display_backend(),
        "runtime_library": versions.get("gtk_runtime_library"),
        "gstreamer_library": versions.get("gstreamer_library"),
        "errors": versions.get("errors", {}),
        "gtk4_typelib": "gtk" in versions and bool(versions.get("gtk")),
        "gdk4_typelib": "gdk" in versions and bool(versions.get("gdk")),
        "gst_typelib": "gstreamer" in versions and bool(versions.get("gstreamer")),
        "gstapp_typelib": versions.get("gstapp") == "available",
    }
    errors = info["errors"]
    if "pygobject" in errors:
        info["status"] = "ERROR"
        info["message"] = _('Не установлен PyGObject: {}').format(errors['pygobject'])
    elif "gtk" in errors or not info["gtk"]:
        info["status"] = "ERROR"
        lib = _('найдена') if info["runtime_library"] else _('не найдена')
        info["message"] = (
            f"GTK4 typelib недоступен: {errors.get('gtk', _('нет Gtk-4.0'))}. "
            f"Библиотека libgtk4 {lib}; нужны python3-module-pygobject3 и libgtk4-gir "
            "(Debian/Ubuntu: python3-gi и gir1.2-gtk-4.0)."
        )
    elif "gstreamer" in errors or not info["gst_typelib"]:
        info["status"] = "ERROR"
        info["message"] = (
            f"GStreamer typelib недоступен: {errors.get('gstreamer', _('нет Gst-1.0'))}. "
            "Нужны libgstreamer1.0-gir (ALT) или gir1.2-gstreamer-1.0 (Debian/Ubuntu)."
        )
    elif not info["gstapp_typelib"]:
        info["status"] = "ERROR"
        info["message"] = (
            _('Недоступен GstApp-1.0. В ALT Linux установите libgst-plugins1.0-gir, в Debian/Ubuntu — gir1.2-gst-plugins-base-1.0.')
        )
    else:
        backend = info["gdk_backend"]
        if backend.get("backend") == "unknown":
            info["status"] = "WARNING"
            info["message"] = _('GTK4 доступен, но графическая сессия не обнаружена')
        elif backend.get("backend") == "xwayland":
            info["status"] = "WARNING"
            info["message"] = _('Фактически используется X11 через XWayland, а не нативный Wayland')
        elif backend.get("warning"):
            info["status"] = "WARNING"
            info["message"] = str(backend["warning"])
        else:
            info["message"] = _('Фактический backend: {}').format(backend.get('label'))
    return info


def _audio_systems() -> dict:
    systems = {
        "pulseaudio": bool(shutil.which("pactl") or shutil.which("pulseaudio")),
        "pipewire": bool(shutil.which("pipewire") or shutil.which("pw-cli") or shutil.which("wpctl")),
        "alsa": bool(Path("/proc/asound").is_dir() or shutil.which("aplay") or shutil.which("arecord")),
    }
    server = ""
    pactl = shutil.which("pactl")
    if pactl:
        try:
            result = subprocess.run(
                [pactl, "info"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if result.returncode == 0:
                for line in result.stdout.splitlines():
                    if line.lower().startswith("server name:"):
                        server = line.split(":", 1)[1].strip()
                        break
        except (OSError, subprocess.TimeoutExpired):
            pass
    return {"available": systems, "pactl_server": server}


def _optional_info() -> dict:
    result: dict = {}
    for key, module in (("numpy", "numpy"), ("opencv", "cv2"), ("onnxruntime", "onnxruntime")):
        try:
            imported = importlib.import_module(module)
            result[key] = str(getattr(imported, "__version__", _('установлен')))
        except Exception:  # noqa: BLE001
            result[key] = None
    try:
        from .effects.models import model_status

        ok, message = model_status()
        result["model"] = {"available": ok, "message": message}
    except Exception as error:  # noqa: BLE001
        result["model"] = {"available": False, "message": str(error)}
    try:
        from .effects.background_blur import blur_diagnostics

        blur = blur_diagnostics()
        result["blur"] = {
            "available": bool(blur.get("available")),
            "message": str(blur.get("message", "")),
        }
    except Exception as error:  # noqa: BLE001
        result["blur"] = {
            "available": False,
            "message": _('модуль размытия недоступен: {}').format(error),
        }
    return result


def _safe_encoders(verify: bool) -> tuple[list[dict], dict]:
    gst, error = _gstreamer_state()
    if gst is None:
        return [], _status("ERROR", _('GStreamer недоступен: {}').format(error))
    try:
        encoder_module = importlib.import_module("camera_recorder.video.encoders")
        encoder_list = encoder_module.verify_all() if verify else encoder_module.detect()
    except Exception as error:  # noqa: BLE001
        return [], _status("ERROR", _('Не удалось проверить кодировщики: {}').format(error))
    data = [
        {
            "factory": info.factory,
            "label": info.label,
            "available": info.available,
            "verified": info.verified,
            "error": info.error,
        }
        for info in encoder_list
    ]
    available = [item for item in data if item["available"]]
    if not available:
        return data, _status("ERROR", _('Не найдено ни одного кодировщика H.264/HEVC'))
    verified = [item for item in data if item["verified"]]
    if verify and not verified:
        return data, _status("ERROR", _('Ни один кодировщик не прошёл проверку'))
    return data, _status("OK", _('Доступно кодировщиков: {}').format(len(available)))


def _safe_cameras() -> tuple[list, dict]:
    try:
        cameras = discover_cameras()
    except Exception as error:  # noqa: BLE001
        return [], _status("ERROR", _('Ошибка обнаружения камер: {}').format(error))
    if not cameras:
        return [], _status("NOT AVAILABLE", _('V4L2-камеры не обнаружены'))
    for camera in cameras:
        if not Path(camera.path).exists():
            return cameras, _status("ERROR", _('Устройство камеры отсутствует: {}').format(camera.path))
    return cameras, _status("OK", _('Найдено камер: {}').format(len(cameras)))


def _safe_audio(cameras) -> tuple[list, dict]:
    try:
        audio = discover_audio(cameras)
    except Exception as error:  # noqa: BLE001
        return [], _status("ERROR", _('Ошибка обнаружения аудио: {}').format(error))
    if not audio:
        return [], _status("NOT AVAILABLE", _('Микрофоны не обнаружены'))
    return audio, _status("OK", _('Найдено источников звука: {}').format(len(audio)))


def collect(verify_encoders: bool = False) -> dict:
    elements = _element_presence()
    cameras, camera_status = _safe_cameras()
    audio, audio_status = _safe_audio(cameras)
    encoder_list, encoder_status = _safe_encoders(verify_encoders)
    optional = _optional_info()
    gstreamer = _gstreamer_info(elements)
    graphics = _graphics_info()
    versions = version_strings()
    versions.update(
        {
            "camera-recorder": __version__,
            "session": os.environ.get("XDG_SESSION_TYPE", "unknown"),
            "wayland": os.environ.get("WAYLAND_DISPLAY", ""),
            "display": os.environ.get("DISPLAY", ""),
        }
    )
    statuses = {
        "graphics": _status(graphics["status"], graphics["message"]),
        "gstreamer": _status(gstreamer["status"], gstreamer["message"]),
        "cameras": camera_status,
        "audio": audio_status,
        "encoders": encoder_status,
        "blur": _status(
            "OK" if optional["blur"]["available"] else "NOT AVAILABLE",
            optional["blur"]["message"],
        ),
    }
    return {
        "system": system_info(),
        "versions": versions,
        "graphics": graphics,
        "gstreamer": gstreamer,
        "elements": elements,
        "cameras": [
            {
                "id": camera.id,
                "name": camera.name,
                "path": camera.path,
                "nodes": list(camera.nodes),
                "driver": camera.driver,
                "vendor": camera.vendor_id,
                "product": camera.product_id,
                "serial": camera.serial,
                "modes": [
                    {
                        "width": mode.width,
                        "height": mode.height,
                        "fps": mode.fps,
                        "mjpeg": mode.mjpeg,
                        "format": mode.format,
                    }
                    for mode in camera.modes
                ],
                "focus": {
                    "supported": camera.focus.supported,
                    "auto": camera.focus.auto_enabled,
                    "absolute": camera.focus.absolute_value,
                    "description": camera.focus.describe(),
                },
            }
            for camera in cameras
        ],
        "audio": [
            {
                "id": device.id,
                "name": device.name,
                "device": device.device,
                "api": device.api,
                "linked_camera": device.linked_camera,
                "default": device.is_default,
            }
            for device in audio
        ],
        "audio_systems": _audio_systems(),
        "encoders": encoder_list,
        "optional": optional,
        "blur": optional["blur"],
        "statuses": statuses,
    }


def _render_status(lines: list[str], title: str, status: dict) -> None:
    lines.append(f"{title}: {status.get('status')} — {status.get('message', '')}")


def format_report(data: dict) -> str:
    lines = [_('Camera Recorder {} — диагностика').format(__version__), ""]
    system = data.get("system", {})
    lines.append(_('== Система =='))
    for label, key in (
        (_('дистрибутив'), "distro"),
        (_('версия'), "version"),
        (_('ядро'), "kernel"),
        (_('архитектура'), "architecture"),
        (_('пользователь'), "user"),
        (_('сессия'), "session_type"),
        (_('рабочий стол'), "desktop"),
    ):
        if system.get(key):
            lines.append(f"{label}: {system[key]}")
    lines.append(f"Flatpak: {_('да') if system.get('flatpak') else _('нет')}")

    graphics = data.get("graphics", {})
    if not graphics:
        versions = data.get("versions", {})
        graphics = {
            "pygobject": versions.get("pygobject"),
            "gtk": versions.get("gtk"),
            "gdk": versions.get("gdk"),
            "gdk_backend": {
                "backend": "unknown",
                "label": versions.get("session", "unknown"),
                "type": "",
                "xwayland": False,
                "session_type": versions.get("session"),
            },
        }
    lines.append("")
    lines.append(_('== Графическая подсистема =='))
    _render_status(lines, _('статус'), data.get("statuses", {}).get("graphics", _status(graphics.get("status", "OK"), graphics.get("message", ""))))
    lines.append(f"PyGObject: {graphics.get('pygobject') or _('не установлен')}")
    lines.append(f"GTK4: {graphics.get('gtk') or _('недоступен')}; GDK: {graphics.get('gdk') or _('недоступен')}")
    backend = graphics.get("gdk_backend", {})
    lines.append(
        "GDK backend: "
        f"{backend.get('label', _('не определён'))} (backend={backend.get('backend', 'unknown')}, "
        f"тип={backend.get('type') or _('нет')}, XWayland={_('да') if backend.get('xwayland') else _('нет')})"
    )
    lines.append(
        _('дисплей: DISPLAY={}, WAYLAND_DISPLAY={}, XDG_SESSION_TYPE={}').format(backend.get('display_env') or '—', backend.get('wayland_env') or '—', backend.get('session_type') or '—')
    )
    if backend.get("warning"):
        lines.append(_('предупреждение: {}').format(backend['warning']))
    lines.append(f"runtime libgtk4: {_('найдена') if graphics.get('runtime_library') else _('не найдена')}")
    errors = graphics.get("errors") or {}
    for key, value in errors.items():
        lines.append(_('ошибка {}: {}').format(key, value))

    gst = data.get("gstreamer", {})
    lines.append("")
    lines.append(_('== GStreamer и мультимедиа =='))
    _render_status(lines, _('статус'), data.get("statuses", {}).get("gstreamer", _status(gst.get("status", "OK"), gst.get("message", ""))))
    if gst:
        lines.append(f"GStreamer: {gst.get('version') or _('недоступен')}")
        lines.append(f"GstApp: {_('доступен') if gst.get('gstapp') else _('недоступен')}")
        lines.append(f"gst-inspect-1.0: {gst.get('gst_inspect') or _('не найден')}")
        for codec_name in ("hevc", "h264", "vp9", "av1", "aac", "opus"):
            codec = gst.get(codec_name, {})
            lines.append(
                f"{codec_name.upper()}: {_('доступен') if codec.get('available') else _('недоступен')} "
                f"(кодировщики: {', '.join(codec.get('encoders') or []) or _('нет')}; "
                f"parser: {_('да') if codec.get('parser') else _('нет')})"
            )
        muxers = gst.get("muxers", {})
        lines.append(
            _('муксеры: ')
            + ", ".join(f"{name}={_('да') if ok else _('нет')}" for name, ok in muxers.items())
        )
        containers = gst.get("containers", {})
        if containers:
            lines.append(
                _('совместимые контейнеры: ')
                + ", ".join(f"{name}={_('да') if ok else _('нет')}" for name, ok in containers.items())
            )
        lines.append(f"обязательные элементы отсутствуют: {', '.join(gst.get('required_missing') or []) or _('нет')}")
    elements = data.get("elements", {})
    missing = [name for name, present in elements.items() if not present]
    if elements:
        lines.append(_('элементы GStreamer: {} из {}').format(len(elements) - len(missing), len(elements)))
        if missing:
            lines.append(_('  отсутствуют: {}').format(', '.join(missing)))
    else:
        lines.append(_('элементы GStreamer: проверить не удалось'))

    lines.append("")
    lines.append(_('== Камеры (V4L2) =='))
    _render_status(lines, _('статус'), data.get("statuses", {}).get("cameras", _status("OK", "")))
    cameras = data.get("cameras", [])
    lines.append(_('Камеры: {}').format(len(cameras)))
    for camera in cameras:
        lines.append(f"- {camera['name']} [{camera['id']}] {camera['path']}")
        lines.append(_('  узлы: {}; драйвер: {}').format(', '.join(camera['nodes']), camera['driver']))
        modes = camera["modes"]
        resolutions = sorted(
            {(mode["width"], mode["height"]) for mode in modes},
            key=lambda item: (item[0] * item[1], item),
        )
        formats = sorted({mode.get("format") or ("MJPG" if mode["mjpeg"] else "YUYV") for mode in modes})
        lines.append(_('  разрешения ({}): ').format(len(resolutions)) + ", ".join(f"{w}×{h}" for w, h in resolutions))
        lines.append(f"  форматы потока: {', '.join(formats) or _('нет')}")
        shown = ", ".join(
            f"{mode['width']}×{mode['height']}@{mode['fps']} {mode.get('format') or ('MJPG' if mode['mjpeg'] else 'YUYV')}"
            for mode in modes[:12]
        )
        lines.append(_('  режимы ({}): {}').format(len(modes), shown) + (" …" if len(modes) > 12 else ""))
        lines.append(f"  {camera['focus']['description']}")

    lines.append("")
    lines.append(_('== Аудио =='))
    _render_status(lines, _('статус'), data.get("statuses", {}).get("audio", _status("OK", "")))
    systems = data.get("audio_systems", {})
    available = systems.get("available", {})
    if available:
        lines.append(
            _('подсистемы: ')
            + ", ".join(f"{name}={_('да') if ok else _('нет')}" for name, ok in available.items())
        )
    if systems.get("pactl_server"):
        lines.append(f"Pulse/PipeWire server: {systems['pactl_server']}")
    audio = data.get("audio", [])
    lines.append(_('Аудиоисточники: {}').format(len(audio)))
    for device in audio:
        lines.append(
            _('- {} [{}], api={}, устройство {}').format(device['name'], device['id'], device.get('api', 'pulse'), device['device'])
        )
    if gst:
        aac = gst.get("aac", {})
        opus = gst.get("opus", {})
        lines.append(f"AAC: {_('доступен') if aac.get('available') else _('недоступен')}")
        lines.append(f"Opus: {_('доступен') if opus.get('available') else _('недоступен')}")

    lines.append("")
    lines.append(_('== Кодировщики видео =='))
    _render_status(lines, _('статус'), data.get("statuses", {}).get("encoders", _status("OK", "")))
    for info in data.get("encoders", []):
        state = _('проверен') if info["verified"] else (_('доступен') if info["available"] else _('нет'))
        if info["error"]:
            state += _(', ошибка: {}').format(info['error'])
        lines.append(f"- {info['factory']}: {state}")

    optional = data.get("optional", {})
    lines.append("")
    lines.append(_('== Необязательные компоненты =='))
    lines.append(f"NumPy: {optional.get('numpy') or _('не установлен')}")
    lines.append(f"OpenCV: {optional.get('opencv') or _('не установлен')}")
    lines.append(f"ONNX Runtime: {optional.get('onnxruntime') or _('не установлен')}")
    model = optional.get("model", {})
    lines.append(f"Модель: {_('доступна') if model.get('available') else _('недоступна')} — {model.get('message', '')}")
    blur = data.get("blur", optional.get("blur", {}))
    lines.append(f"Размытие фона: {_('доступно') if blur.get('available') else _('недоступно')} — {blur.get('message', '')}")
    return "\n".join(lines)


def write_report(data: dict) -> Path:
    directory = ensure_dir(log_dir())
    path = directory / f"diagnostics-{datetime.now():%Y-%m-%d_%H-%M-%S}.log"
    path.write_text(format_report(data) + "\n", encoding="utf-8")
    return path


def run_diagnostics(verify_encoders: bool = False) -> int:
    data = collect(verify_encoders=verify_encoders)
    report = format_report(data)
    print(report)
    path = write_report(data)
    print(_('\nОтчёт сохранён: {}').format(path))
    statuses = data.get("statuses", {})
    if any(status.get("status") == "ERROR" for status in statuses.values()):
        return 1
    return 0


def list_devices() -> int:
    cameras, camera_status = _safe_cameras()
    audio, audio_status = _safe_audio(cameras)
    print(_('Камеры: {} ({})').format(len(cameras), camera_status['status']))
    for camera in cameras:
        print(f"  {camera.name}: {camera.path} (id {camera.id})")
        print(_('    режимов: {}; {}').format(len(camera.modes), camera.focus.describe()))
    print(_('Аудиоисточники: {} ({})').format(len(audio), audio_status['status']))
    for device in audio:
        print(f"  {device.label} [{device.api}]: {device.device}")
    encoder_list, encoder_status = _safe_encoders(False)
    print(_('Кодировщики: {}').format(encoder_status['status']))
    for info in encoder_list:
        print(f"  {info['factory']}: {_('есть') if info['available'] else _('нет')}")
    return 1 if camera_status["status"] == "ERROR" or audio_status["status"] == "ERROR" else 0


def self_test(seconds: int = 5, test_source: bool = True, output_dir: Path | None = None, audio: bool = False) -> int:
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
    except Exception as error:  # noqa: BLE001
        print(_('GStreamer/PyGObject недоступны: {}').format(error), file=sys.stderr)
        return 2
    try:
        if not Gst.is_initialized():
            Gst.init(None)
    except Exception as error:  # noqa: BLE001
        print(_('Не удалось инициализировать GStreamer: {}').format(error), file=sys.stderr)
        return 2
    camera = None
    if not test_source:
        cameras, camera_status = _safe_cameras()
        if not cameras:
            print(_('Камера не найдена ({})').format(camera_status['message']), file=sys.stderr)
            return 2
        camera = cameras[0]
    try:
        encoder_info = importlib.import_module("camera_recorder.video.encoders")
        info = encoder_info.select("auto")
    except Exception as error:  # noqa: BLE001
        print(_('Не найден работоспособный видеокодировщик: {}').format(error), file=sys.stderr)
        return 2
    directory = output_dir or default_output_dir()
    if not directory.is_dir():
        directory = Path.home()
    path = unique_path(directory, recording_file_name())
    part = path.with_name(path.name + ".part")

    pipeline = Gst.Pipeline.new("self-test")
    elements = []
    try:
        if camera is not None:
            source = Gst.ElementFactory.make("v4l2src", "source")
            if source is None:
                raise RuntimeError(_('элемент v4l2src недоступен'))
            source.set_property("device", camera.path)
            source.set_property("do-timestamp", True)
            mode = next((item for item in camera.modes if item.width <= 1280), camera.modes[0])
            from .video.pipeline import capture_caps_string

            caps = Gst.Caps.from_string(
                capture_caps_string(mode.width, mode.height, mode.fps, mode.format, mode.mjpeg)
            )
            elements.append(source)
            elements.append(Gst.ElementFactory.make("capsfilter", "caps"))
            elements[-1].set_property("caps", caps)
            if mode.mjpeg:
                elements.append(Gst.ElementFactory.make("jpegdec", "jpeg"))
        else:
            source = Gst.ElementFactory.make("videotestsrc", "source")
            if source is None:
                raise RuntimeError(_('элемент videotestsrc недоступен'))
            source.set_property("is-live", True)
            source.set_property("pattern", "smpte")
            elements.append(source)
            elements.append(Gst.ElementFactory.make("capsfilter", "caps"))
            elements[-1].set_property(
                "caps", Gst.Caps.from_string("video/x-raw,width=640,height=480,framerate=15/1")
            )
        elements.append(Gst.ElementFactory.make("videoconvert", "convert"))
        encoder = Gst.ElementFactory.make(info.factory, "encoder")
        if encoder is None:
            raise RuntimeError(_('элемент {} недоступен').format(info.factory))
        if encoder.find_property("bitrate") is not None:
            encoder.set_property("bitrate", 500)
        elements.append(encoder)
        elements.append(Gst.ElementFactory.make(info.parser, "parser"))
        mux = Gst.ElementFactory.make("mp4mux", "mux")
        if mux is None:
            raise RuntimeError(_('элемент mp4mux недоступен'))
        elements.append(mux)
        sink = Gst.ElementFactory.make("filesink", "sink")
        if sink is None:
            raise RuntimeError(_('элемент filesink недоступен'))
        sink.set_property("location", str(part))
        sink.set_property("sync", False)
        elements.append(sink)

        for element in elements:
            if element is None or not pipeline.add(element):
                raise RuntimeError(_('Не удалось собрать pipeline self-test'))
        for left, right in zip(elements, elements[1:]):
            if not left.link(right):
                raise RuntimeError(_('Не удалось связать {} → {}').format(left.get_name(), right.get_name()))

        if audio:
            audio_module = importlib.import_module("camera_recorder.audio")
            devices = discover_audio([camera] if camera is not None else [])
            if not devices:
                raise RuntimeError(_('микрофоны не обнаружены'))
            device = devices[0]
            audio_module.build_audio_branch(
                pipeline, device, 100, mux, codec="aac", bitrate_kbps=128
            )
            print(_('Аудио: {} [{}]').format(device.label, device.api))

        result = pipeline.set_state(Gst.State.PLAYING)
        bus = pipeline.get_bus()
        if result == Gst.StateChangeReturn.FAILURE:
            raise RuntimeError(_('pipeline self-test не запустился'))
        deadline = time.monotonic() + max(1, seconds)
        while time.monotonic() < deadline:
            message = bus.timed_pop_filtered(100 * Gst.MSECOND, Gst.MessageType.ERROR)
            if message is not None:
                error, debug = message.parse_error()
                raise RuntimeError(_('Ошибка pipeline: {} ({})').format(error.message, debug))
        pipeline.send_event(Gst.Event.new_eos())
        message = bus.timed_pop_filtered(20 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        if message is not None and message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            raise RuntimeError(_('Ошибка pipeline: {} ({})').format(error.message, debug))
        pipeline.set_state(Gst.State.NULL)
        if message is None or message.type != Gst.MessageType.EOS:
            raise RuntimeError(_('EOS не получен: MP4 не финализирован'))
        if not part.exists() or part.stat().st_size == 0:
            raise RuntimeError(_('Файл записи пуст'))
        part.replace(path)
    except Exception as error:  # noqa: BLE001
        pipeline.set_state(Gst.State.NULL)
        part.unlink(missing_ok=True)
        print(str(error), file=sys.stderr)
        return 3
    print(_('Запись: {} ({}), кодировщик {}').format(path, human_bytes(path.stat().st_size), info.factory))
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        result = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_name,codec_type,width,height",
                "-of",
                "default=nw=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            print(result.stdout.strip())
        else:
            print(f"ffprobe: {result.stderr.strip()}", file=sys.stderr)
    return 0
