"""Обнаружение камер по sysfs и V4L2, без жёстких /dev/videoN."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

from . import v4l2
from .device import CameraDevice

log = logging.getLogger(__name__)

SYSFS_VIDEO = Path("/sys/class/video4linux")
BY_ID = Path("/dev/v4l/by-id")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _usb_details(device_dir: Path) -> tuple[str, str, str, str]:
    """Возвращает vendor, product, serial и человекочитаемое имя USB-устройства."""
    current = device_dir
    for _ in range(8):
        vendor = _read(current / "idVendor")
        product = _read(current / "idProduct")
        if vendor and product:
            name = _read(current / "product") or _read(current / "manufacturer")
            return vendor.lower(), product.lower(), _read(current / "serial"), name
        if current.parent == current:
            break
        current = current.parent
    return "", "", "", ""


def _by_id_link(path: str) -> str | None:
    try:
        entries = list(BY_ID.iterdir())
    except OSError:
        return None
    target = os.path.realpath(path)
    for entry in entries:
        if not entry.name.endswith("-video-index0"):
            continue
        try:
            if os.path.realpath(entry) == target:
                return entry.name
        except OSError:
            continue
    return None


def _stable_id(vendor: str, product: str, serial: str, bus_info: str, path: str, group_key: str) -> str:
    if vendor or product:
        suffix = serial or re.sub(r"[^A-Za-z0-9_.-]+", "-", bus_info).strip("-") or Path(group_key).name
        return f"usb-{vendor}:{product}-{suffix}"
    by_id = _by_id_link(path)
    if by_id:
        return f"by-id:{by_id}"
    return f"sysfs:{Path(group_key).name}"


def _node_info(path: str) -> tuple[v4l2.Capability | None, list[v4l2.VideoMode]]:
    try:
        capability = v4l2.query_capability(path)
    except OSError as error:
        log.warning("%s: не удалось прочитать возможности: %s", path, error)
        return None, []
    if not capability.is_capture:
        log.debug("%s: не capture-узел (%s)", path, capability.card)
        return capability, []
    modes = v4l2.enumerate_modes(path)
    return capability, modes


def discover_cameras() -> list[CameraDevice]:
    try:
        entries = sorted(SYSFS_VIDEO.glob("video*"), key=lambda item: item.name)
    except OSError as error:
        log.warning("каталог %s недоступен: %s", SYSFS_VIDEO, error)
        return []

    groups: dict[str, dict] = {}
    for entry in entries:
        name = entry.name
        path = f"/dev/{name}"
        if not Path(path).exists():
            continue
        device_link = entry / "device"
        try:
            group_key = str(device_link.resolve())
        except OSError:
            group_key = str(entry)
        group = groups.setdefault(
            group_key,
            {"nodes": [], "name": _read(entry / "name"), "device_dir": device_link, "paths": []},
        )
        group["nodes"].append(name)
        group["paths"].append(path)
        if not group["name"]:
            group["name"] = _read(entry / "name")

    cameras: list[CameraDevice] = []
    for group_key, group in groups.items():
        paths = group["paths"]
        chosen_path = ""
        chosen_modes: list[v4l2.VideoMode] = []
        chosen_caps: v4l2.Capability | None = None
        for path in paths:
            capabilities, modes = _node_info(path)
            if capabilities is None:
                continue
            if not modes:
                log.info("%s: нет режимов video/x-raw (metadata или занят)", path)
                continue
            chosen_path, chosen_modes, chosen_caps = path, modes, capabilities
            break
        if not chosen_path:
            log.warning("у камеры «%s» нет узла с видеопотоком: %s", group["name"], paths)
            continue

        device_dir = group["device_dir"]
        try:
            resolved = device_dir.resolve()
        except OSError:
            resolved = Path("/")
        vendor, product, serial, usb_name = _usb_details(resolved)
        name = chosen_caps.card if chosen_caps and chosen_caps.card else (usb_name or group["name"] or chosen_path)
        bus_info = chosen_caps.bus_info if chosen_caps else ""
        camera_id = _stable_id(vendor, product, serial, bus_info, chosen_path, group_key)
        focus = v4l2.focus_capabilities(chosen_path)
        camera = CameraDevice(
            id=camera_id,
            name=name,
            path=chosen_path,
            nodes=tuple(sorted(paths)),
            driver=chosen_caps.driver if chosen_caps else "",
            vendor_id=vendor,
            product_id=product,
            serial=serial,
            modes=tuple(chosen_modes),
            focus=focus,
        )
        log.info(
            "камера: %s id=%s node=%s узлы=%s режимов=%d; %s",
            camera.name,
            camera.id,
            camera.path,
            ",".join(camera.nodes),
            len(camera.modes),
            focus.describe(),
        )
        cameras.append(camera)

    cameras.sort(key=lambda camera: (camera.name.lower(), camera.path))
    return cameras


def signature(cameras: list[CameraDevice]) -> tuple[str, ...]:
    return tuple(sorted(f"{camera.id}:{camera.path}" for camera in cameras))
