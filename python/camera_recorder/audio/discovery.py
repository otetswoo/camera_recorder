"""Обнаружение микрофонов через PulseAudio/PipeWire/ALSA."""

from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from typing import Any

from ..camera.device import CameraDevice
from .devices import AudioDevice

log = logging.getLogger(__name__)


def _run_pactl(*arguments: str) -> str | None:
    try:
        result = subprocess.run(
            ["pactl", *arguments],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        log.info("pactl недоступен: %s", error)
        return None
    if result.returncode != 0:
        log.warning("pactl %s завершился с кодом %s", " ".join(arguments), result.returncode)
        return None
    return result.stdout


def _default_source() -> str | None:
    output = _run_pactl("get-default-source")
    if not output:
        return None
    name = output.strip()
    if not name or name == "@DEFAULT_SOURCE@" or name.endswith(".monitor"):
        return None
    return name


def _parse_usb(components: str) -> tuple[str, str] | None:
    match = re.search(r"(?i)usb[^0-9a-f]*([0-9a-f]{4}):([0-9a-f]{4})", components)
    if not match:
        return None
    return match.group(1).lower(), match.group(2).lower()


def _match_camera(cameras: list[CameraDevice], components: str) -> CameraDevice | None:
    usb = _parse_usb(components)
    if usb is None:
        return None
    vendor, product = usb
    return next(
        (
            camera
            for camera in cameras
            if camera.vendor_id == vendor and camera.product_id == product
        ),
        None,
    )


def _clean(text: str | None) -> str:
    if not text or text == "(null)":
        return ""
    return text.replace("Analog Stereo", "").replace("Digital Stereo", "").strip(" -—")


def _friendly_name(
    source_name: str,
    description: str,
    properties: dict[str, Any],
    camera: CameraDevice | None,
) -> str:
    haystack = " ".join(
        [
            source_name,
            description,
            str(properties.get("node.description", "")),
            str(properties.get("device.description", "")),
            str(properties.get("alsa.card_name", "")),
            str(properties.get("device.product.name", "")),
        ]
    ).lower()
    if "xzdcam" in haystack:
        return "XZDCam — Встроенный микрофон"
    if camera is not None and ("usb" in haystack or camera.vendor_id):
        return f"{camera.name} — Встроенный микрофон"
    if "usb" in haystack and "microphone" in haystack:
        return "USB-микрофон"
    if "realtek" in haystack:
        return "Аудиовход Realtek"
    if "analog" in haystack or "hda" in haystack or "pci" in haystack:
        return "Встроенный микрофон ноутбука"
    for key in ("node.description", "device.description", "node.nick", "alsa.card_name"):
        value = _clean(str(properties.get(key, "")))
        if value:
            return value
    return _clean(description) or source_name


def discover_audio(cameras: list[CameraDevice] | None = None) -> list[AudioDevice]:
    cameras = cameras or []
    output = _run_pactl("-f", "json", "list", "sources")
    if output:
        try:
            items = json.loads(output)
        except json.JSONDecodeError as error:
            log.warning("не удалось разобрать JSON pactl: %s", error)
            items = []
        if isinstance(items, list):
            devices: list[AudioDevice] = []
            default = _default_source()
            used_names: dict[str, int] = {}
            for item in items:
                name = str(item.get("name", ""))
                if not name or name.endswith(".monitor") or ".monitor." in name:
                    continue
                properties = item.get("properties") or {}
                if not isinstance(properties, dict):
                    properties = {}
                components = str(properties.get("alsa.components", ""))
                camera = _match_camera(cameras, components)
                description = str(item.get("description") or "")
                friendly = _friendly_name(name, description, properties, camera)
                count = used_names.get(friendly, 0) + 1
                used_names[friendly] = count
                if count > 1:
                    friendly = f"{friendly} ({count})"
                devices.append(
                    AudioDevice(
                        id=f"pulse:{name}",
                        name=friendly,
                        device=name,
                        linked_camera=camera.id if camera else None,
                        is_default=name == default,
                    )
                )
            devices.sort(key=lambda device: (not device.is_default, device.name.lower()))
            if devices:
                log.info("аудиоисточники: %s", ", ".join(device.label for device in devices))
                return devices
    return _fallback_devices(cameras)


def _fallback_devices(cameras: list[CameraDevice]) -> list[AudioDevice]:
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
    except (ImportError, ValueError):
        return []
    monitor = None
    try:
        if not Gst.is_initialized():
            Gst.init(None)
        monitor = Gst.DeviceMonitor.new()
        monitor.add_filter("Audio/Source", Gst.Caps.from_string("audio/x-raw"))
        monitor.start()
        result: list[AudioDevice] = []
        default = _default_source()
        used: set[str] = set()
        for device in monitor.get_devices():
            properties = device.get_properties()
            api = str(properties.get_string("device.api") or "").lower() if properties else ""
            if api not in ("pulse", "pipewire", "alsa", ""):
                log.debug("аудиоустройство с неподдерживаемым API пропущено: %s", api)
                continue
            display = device.get_display_name() or "Микрофон"
            if api == "alsa":
                card = ""
                number = ""
                if properties:
                    card = str(properties.get_string("alsa.card") or "")
                    number = str(properties.get_string("alsa.device") or "")
                if card and number:
                    hardware = f"plughw:{card},{number}"
                else:
                    # Без номера карты/устройства alsasrc не сможет открыть
                    # конкретный источник; оставляем запись только с явным device.
                    candidates = []
                    if properties:
                        for key in ("api.alsa.path", "device.name", "node.name"):
                            value = properties.get_string(key)
                            if value:
                                candidates.append(str(value))
                                break
                    hardware = candidates[0] if candidates else ""
                if not hardware:
                    log.debug("ALSA-устройство без пригодного идентификатора: %s", display)
                    continue
                value = hardware
                device_id = f"alsa:{hardware}"
                key = device_id
                if key in used:
                    continue
                used.add(key)
                result.append(
                    AudioDevice(
                        id=device_id,
                        name=display,
                        device=value,
                        is_default=bool(not result and not default),
                        api="alsa",
                    )
                )
                continue
            name = None
            if properties:
                for key_name in ("pulse.name", "node.name", "device.name"):
                    value = properties.get_string(key_name)
                    if value:
                        name = value
                        break
            value = name or display
            device_id = f"pulse:{value}"
            if device_id in used:
                continue
            used.add(device_id)
            result.append(
                AudioDevice(
                    id=device_id,
                    name=display,
                    device=value,
                    is_default=value == default,
                    api="pulse",
                )
            )
        return result
    except Exception as error:  # noqa: BLE001
        log.warning("резервное обнаружение аудио не удалось: %s", error)
        return []
    finally:
        if monitor is not None:
            try:
                monitor.stop()
            except Exception:  # noqa: BLE001
                pass


def probe_audio(device: AudioDevice, timeout: float = 1.0) -> tuple[bool, str]:
    """Проверяет, что источник переходит в PLAYING."""
    try:
        factory = device.source_factory
    except ValueError as error:
        return False, str(error)
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
    except (ImportError, ValueError) as error:
        return False, str(error)
    if not Gst.is_initialized():
        Gst.init(None)
    pipeline = Gst.Pipeline.new("audio-probe")
    source = Gst.ElementFactory.make(factory, None)
    sink = Gst.ElementFactory.make("fakesink", None)
    if source is None or sink is None:
        missing = source is None and factory or "fakesink"
        return False, f"элемент {missing} недоступен в GStreamer"
    if device.device:
        if source.find_property("device") is None:
            return False, f"источник {factory} не поддерживает выбор устройства"
        source.set_property("device", device.device)
    source.set_property("do-timestamp", True)
    sink.set_property("sync", False)
    pipeline.add(source)
    pipeline.add(sink)
    if not source.link(sink):
        return False, "не удалось связать аудиоисточник"
    try:
        pipeline.set_state(Gst.State.PLAYING)
        bus = pipeline.get_bus()
        deadline = time.monotonic() + max(0.3, timeout)
        while time.monotonic() < deadline:
            remaining = max(1, int((deadline - time.monotonic()) * Gst.SECOND))
            message = bus.timed_pop_filtered(
                remaining, Gst.MessageType.ERROR | Gst.MessageType.STATE_CHANGED
            )
            if message is not None and message.type == Gst.MessageType.ERROR:
                error, _debug = message.parse_error()
                return False, error.message
            _result, state, _pending = pipeline.get_state(0)
            if state == Gst.State.PLAYING:
                return True, ""
        _result, state, _pending = pipeline.get_state(0)
        return False, f"состояние {state.value_nick}"
    except Exception as error:  # noqa: BLE001
        return False, str(error)
    finally:
        pipeline.set_state(Gst.State.NULL)
