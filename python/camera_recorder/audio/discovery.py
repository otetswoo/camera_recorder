"""Обнаружение микрофонов через PulseAudio/PipeWire/ALSA."""

from __future__ import annotations
from ..i18n import _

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


def _match_camera(cameras: list[CameraDevice], text: str) -> CameraDevice | None:
    """Сопоставляет аудиоисточник с камерой по USB VID/PID или имени модели.

    Микрофон USB-камеры не обязан быть привязан к тому же /dev/videoN,
    поэтому используется независимый идентификатор USB-устройства.
    """
    if not cameras or not text:
        return None
    usb = _parse_usb(text)
    if usb is not None:
        vendor, product = usb
        by_usb = next(
            (
                camera
                for camera in cameras
                if camera.vendor_id.lower() == vendor and camera.product_id.lower() == product
            ),
            None,
        )
        if by_usb is not None:
            return by_usb
    normalized = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    if not normalized:
        return None
    matches: list[CameraDevice] = []
    for camera in cameras:
        name = re.sub(r"[^a-z0-9]+", " ", camera.name.lower()).strip()
        if len(name) >= 4 and name in normalized:
            matches.append(camera)
    return matches[0] if len(matches) == 1 else None


def _property_text(properties: dict[str, Any] | None, *extra: str) -> str:
    parts = [str(value) for value in extra if value]
    if properties:
        for key in (
            "alsa.components",
            "alsa.card_name",
            "alsa.long_card_name",
            "alsa.name",
            "device.description",
            "device.product.name",
            "device.name",
            "node.description",
            "node.name",
        ):
            value = properties.get(key)
            if value:
                parts.append(str(value))
    return " ".join(parts)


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
    haystack = _property_text(properties, source_name, description).lower()
    if camera is not None:
        return _('{} — Встроенный микрофон').format(camera.name)
    if "usb" in haystack and ("microphone" in haystack or "camera" in haystack):
        cleaned = _clean(description)
        return _('{} — USB-микрофон').format(cleaned) if cleaned else _('USB-микрофон')
    if "usb" in haystack and "microphone" in haystack:
        return _('USB-микрофон')
    if "realtek" in haystack:
        return _('Аудиовход Realtek')
    if "analog" in haystack or "hda" in haystack or "pci" in haystack:
        return _('Встроенный микрофон ноутбука')
    for key in (
        "device.description",
        "node.description",
        "device.product.name",
        "node.nick",
        "alsa.card_name",
    ):
        value = _clean(str(properties.get(key, "")))
        if value:
            return value
    return _clean(description) or _clean(source_name) or source_name


def _pactl_text_sources() -> list[dict[str, Any]]:
    """Резервный разбор `pactl list sources` для старых версий PulseAudio."""
    output = _run_pactl("list", "sources")
    if not output:
        return []
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if line.startswith("Source #"):
            if current is not None and current.get("name"):
                items.append(current)
            current = {"name": "", "description": "", "properties": {}}
            continue
        if current is None:
            continue
        if line.startswith("Name:"):
            current["name"] = line.split(":", 1)[1].strip()
        elif line.startswith("Description:"):
            current["description"] = line.split(":", 1)[1].strip()
        elif "=" in line and current.get("name"):
            key, value = line.split("=", 1)
            key = key.strip()
            if key in (
                "device.description",
                "device.product.name",
                "device.name",
                "alsa.card_name",
                "alsa.components",
                "node.name",
                "node.description",
            ):
                current["properties"][key] = value.strip().strip('"')
    if current is not None and current.get("name"):
        items.append(current)
    return items


def _devices_from_pactl_items(
    items: list[dict[str, Any]],
    cameras: list[CameraDevice],
) -> list[AudioDevice]:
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
        description = str(item.get("description") or "")
        camera = _match_camera(cameras, _property_text(properties, name, description))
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
    return devices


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
            devices = _devices_from_pactl_items(items, cameras)
            if devices:
                log.info("аудиоисточники: %s", ", ".join(device.label for device in devices))
                return devices
    # В старом PulseAudio (часто XFCE4) нет `pactl -f json`; разбираем
    # текстовый список, чтобы монитор уровня использовал pulsesrc.
    text_devices = _devices_from_pactl_items(_pactl_text_sources(), cameras)
    if text_devices:
        log.info("аудиоисточники: %s", ", ".join(device.label for device in text_devices))
        return text_devices
    return _fallback_devices(cameras)


def _structure_properties(properties) -> dict[str, str]:
    result: dict[str, str] = {}
    if properties is None:
        return result
    for key in (
        "device.api",
        "api.alsa.path",
        "alsa.card",
        "alsa.device",
        "alsa.components",
        "alsa.card_name",
        "alsa.long_card_name",
        "alsa.name",
        "device.description",
        "device.product.name",
        "device.name",
        "node.description",
        "node.name",
        "pulse.name",
    ):
        try:
            value = properties.get_string(key)
        except Exception:  # noqa: BLE001 - свойство может отсутствовать
            value = None
        if value:
            result[key] = str(value)
    return result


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
            props = _structure_properties(device.get_properties())
            api = props.get("device.api", "").lower()
            if api not in ("pulse", "pipewire", "alsa", ""):
                log.debug("аудиоустройство с неподдерживаемым API пропущено: %s", api)
                continue
            display = device.get_display_name() or _('Микрофон')
            camera = _match_camera(cameras, _property_text(props, display))
            friendly = _friendly_name(display, display, props, camera)
            if api == "alsa":
                card = props.get("alsa.card", "")
                number = props.get("alsa.device", "")
                if card and number:
                    hardware = f"plughw:{card},{number}"
                else:
                    # Без номера карты/устройства alsasrc не сможет открыть
                    # конкретный источник; оставляем запись только с явным device.
                    hardware = ""
                    for key_name in ("api.alsa.path", "device.name", "node.name"):
                        value = props.get(key_name)
                        if value:
                            hardware = value
                            break
                if not hardware:
                    log.debug("ALSA-устройство без пригодного идентификатора: %s", display)
                    continue
                device_id = f"alsa:{hardware}"
                if device_id in used:
                    continue
                used.add(device_id)
                result.append(
                    AudioDevice(
                        id=device_id,
                        name=friendly,
                        device=hardware,
                        linked_camera=camera.id if camera else None,
                        is_default=bool(not result and not default),
                        api="alsa",
                    )
                )
                continue
            name = None
            for key_name in ("pulse.name", "node.name", "device.name"):
                value = props.get(key_name)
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
                    name=friendly,
                    device=value,
                    linked_camera=camera.id if camera else None,
                    is_default=value == default,
                    api="pulse",
                )
            )
        result.sort(
            key=lambda device: (
                not device.is_default,
                device.api == "alsa",
                device.name.lower(),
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
        return False, _('элемент {} недоступен в GStreamer').format(missing)
    if device.device:
        if source.find_property("device") is None:
            return False, _('источник {} не поддерживает выбор устройства').format(factory)
        source.set_property("device", device.device)
    if source.find_property("do-timestamp") is not None:
        source.set_property("do-timestamp", True)
    sink.set_property("sync", False)
    pipeline.add(source)
    pipeline.add(sink)
    if not source.link(sink):
        return False, _('не удалось связать аудиоисточник')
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
        return False, _('состояние {}').format(state.value_nick)
    except Exception as error:  # noqa: BLE001
        return False, str(error)
    finally:
        pipeline.set_state(Gst.State.NULL)
