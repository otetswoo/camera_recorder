"""Диагностика окружения и консольные проверки."""

from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__
from .audio.discovery import discover_audio
from .camera.discovery import discover_cameras
from .effects.background_blur import blur_available
from .utils.paths import default_output_dir, ensure_dir, human_bytes, log_dir, recording_file_name, unique_path
from .video import encoders

log = logging.getLogger(__name__)

ELEMENTS = (
    "gtk4paintablesink",
    "v4l2src",
    "jpegdec",
    "videoconvert",
    "videorate",
    "tee",
    "queue",
    "vah265enc",
    "x265enc",
    "vah264enc",
    "x264enc",
    "openh264enc",
    "h265parse",
    "h264parse",
    "mp4mux",
    "filesink",
    "pulsesrc",
    "alsasrc",
    "level",
    "volume",
    "avenc_aac",
    "aacparse",
)


def _versions() -> dict[str, str]:
    result = {"python": sys.version.split()[0], "platform": platform.platform(), "camera-recorder": __version__}
    try:
        import gi

        result["pygobject"] = gi.__version__
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        result["gtk"] = f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}"
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        if not Gst.is_initialized():
            Gst.init(None)
        result["gstreamer"] = ".".join(str(part) for part in Gst.version())
    except (ImportError, ValueError) as error:
        result["gi.error"] = str(error)
    result["session"] = os.environ.get("XDG_SESSION_TYPE", "unknown")
    result["wayland"] = os.environ.get("WAYLAND_DISPLAY", "")
    result["display"] = os.environ.get("DISPLAY", "")
    return result


def _element_presence() -> dict[str, bool]:
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        if not Gst.is_initialized():
            Gst.init(None)
        return {name: Gst.ElementFactory.find(name) is not None for name in ELEMENTS}
    except (ImportError, ValueError):
        return {}


def collect(verify_encoders: bool = False) -> dict:
    cameras = discover_cameras()
    audio = discover_audio(cameras)
    encoder_list = encoders.verify_all() if verify_encoders else encoders.detect()
    blur_ok, blur_message = blur_available()
    return {
        "versions": _versions(),
        "elements": _element_presence(),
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
                    {"width": mode.width, "height": mode.height, "fps": mode.fps, "mjpeg": mode.mjpeg}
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
                "linked_camera": device.linked_camera,
                "default": device.is_default,
            }
            for device in audio
        ],
        "encoders": [
            {
                "factory": info.factory,
                "label": info.label,
                "available": info.available,
                "verified": info.verified,
                "error": info.error,
            }
            for info in encoder_list
        ],
        "blur": {"available": blur_ok, "message": blur_message},
    }


def format_report(data: dict) -> str:
    lines = [f"Camera Recorder {__version__} — диагностика", ""]
    versions = data.get("versions", {})
    for key in ("python", "pygobject", "gtk", "gstreamer", "session", "wayland", "display", "platform"):
        if versions.get(key):
            lines.append(f"{key}: {versions[key]}")
    elements = data.get("elements", {})
    missing = [name for name, present in elements.items() if not present]
    lines.append(f"элементы GStreamer: {len(elements) - len(missing)} из {len(elements)}")
    if missing:
        lines.append(f"  отсутствуют: {', '.join(missing)}")

    cameras = data.get("cameras", [])
    lines.append("")
    lines.append(f"Камеры: {len(cameras)}")
    for camera in cameras:
        lines.append(f"- {camera['name']} [{camera['id']}] {camera['path']}")
        lines.append(f"  узлы: {', '.join(camera['nodes'])}; драйвер: {camera['driver']}")
        modes = camera["modes"]
        shown = ", ".join(
            f"{mode['width']}×{mode['height']}@{mode['fps']}" + (" MJPEG" if mode["mjpeg"] else "")
            for mode in modes[:12]
        )
        lines.append(f"  режимы ({len(modes)}): {shown}" + (" …" if len(modes) > 12 else ""))
        lines.append(f"  {camera['focus']['description']}")

    lines.append("")
    audio = data.get("audio", [])
    lines.append(f"Аудиоисточники: {len(audio)}")
    for device in audio:
        lines.append(f"- {device['name']} [{device['id']}], устройство {device['device']}")

    lines.append("")
    lines.append("Кодировщики:")
    for info in data.get("encoders", []):
        state = "проверен" if info["verified"] else ("доступен" if info["available"] else "нет")
        if info["error"]:
            state += f", ошибка: {info['error']}"
        lines.append(f"- {info['factory']}: {state}")

    blur = data.get("blur", {})
    lines.append("")
    lines.append(f"Размытие фона: {'доступно' if blur.get('available') else 'недоступно'} — {blur.get('message', '')}")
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
    print(f"\nОтчёт сохранён: {path}")
    return 0


def list_devices() -> int:
    cameras = discover_cameras()
    audio = discover_audio(cameras)
    print(f"Камеры: {len(cameras)}")
    for camera in cameras:
        print(f"  {camera.name}: {camera.path} (id {camera.id})")
        print(f"    режимов: {len(camera.modes)}; {camera.focus.describe()}")
    print(f"Аудиоисточники: {len(audio)}")
    for device in audio:
        print(f"  {device.label}: {device.device}")
    print("Кодировщики:")
    for info in encoders.detect():
        print(f"  {info.factory}: {'есть' if info.available else 'нет'}")
    return 0


def self_test(seconds: int = 5, test_source: bool = True, output_dir: Path | None = None) -> int:
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    if not Gst.is_initialized():
        Gst.init(None)
    camera = None
    if not test_source:
        cameras = discover_cameras()
        if not cameras:
            print("Камера не найдена", file=sys.stderr)
            return 2
        camera = cameras[0]
    info = encoders.select("auto")
    directory = output_dir or default_output_dir()
    if not directory.is_dir():
        directory = Path.home()
    path = unique_path(directory, recording_file_name())
    part = path.with_name(path.name + ".part")

    pipeline = Gst.Pipeline.new("self-test")
    elements = []
    if camera is not None:
        source = Gst.ElementFactory.make("v4l2src", "source")
        source.set_property("device", camera.path)
        source.set_property("do-timestamp", True)
        mode = next((item for item in camera.modes if item.width <= 1280), camera.modes[0])
        media = "image/jpeg" if mode.mjpeg else "video/x-raw"
        caps = Gst.Caps.from_string(
            f"{media},width={mode.width},height={mode.height},framerate={mode.fps}/1"
        )
        elements.append(source)
        elements.append(Gst.ElementFactory.make("capsfilter", "caps"))
        elements[-1].set_property("caps", caps)
        if mode.mjpeg:
            elements.append(Gst.ElementFactory.make("jpegdec", "jpeg"))
    else:
        source = Gst.ElementFactory.make("videotestsrc", "source")
        source.set_property("is-live", True)
        source.set_property("pattern", "smpte")
        elements.append(source)
        elements.append(Gst.ElementFactory.make("capsfilter", "caps"))
        elements[-1].set_property(
            "caps", Gst.Caps.from_string("video/x-raw,width=640,height=480,framerate=15/1")
        )
    elements.append(Gst.ElementFactory.make("videoconvert", "convert"))
    encoder = Gst.ElementFactory.make(info.factory, "encoder")
    if encoder.find_property("bitrate") is not None:
        encoder.set_property("bitrate", 500)
    elements.append(encoder)
    elements.append(Gst.ElementFactory.make(info.parser, "parser"))
    elements.append(Gst.ElementFactory.make("mp4mux", "mux"))
    sink = Gst.ElementFactory.make("filesink", "sink")
    sink.set_property("location", str(part))
    sink.set_property("sync", False)
    elements.append(sink)

    for element in elements:
        if element is None or not pipeline.add(element):
            print("Не удалось собрать pipeline self-test", file=sys.stderr)
            return 2
    for left, right in zip(elements, elements[1:]):
        if not left.link(right):
            print(f"Не удалось связать {left.get_name()} → {right.get_name()}", file=sys.stderr)
            return 2

    pipeline.set_state(Gst.State.PLAYING)
    bus = pipeline.get_bus()
    deadline = time.monotonic() + max(1, seconds)
    while time.monotonic() < deadline:
        message = bus.timed_pop_filtered(100 * Gst.MSECOND, Gst.MessageType.ERROR)
        if message is not None:
            error, debug = message.parse_error()
            print(f"Ошибка pipeline: {error.message} ({debug})", file=sys.stderr)
            pipeline.set_state(Gst.State.NULL)
            return 3
    pipeline.send_event(Gst.Event.new_eos())
    message = bus.timed_pop_filtered(20 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
    pipeline.set_state(Gst.State.NULL)
    if message is None or message.type != Gst.MessageType.EOS:
        print("EOS не получен: MP4 не финализирован", file=sys.stderr)
        return 4
    if not part.exists() or part.stat().st_size == 0:
        print("Файл записи пуст", file=sys.stderr)
        return 5
    part.replace(path)
    print(f"Запись: {path} ({human_bytes(path.stat().st_size)}), кодировщик {info.factory}")
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "default=nw=1", str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            print(result.stdout.strip())
        else:
            print(f"ffprobe: {result.stderr.strip()}", file=sys.stderr)
    return 0
