"""Проверка зависимостей и определение графического backend без привязки к рабочему столу."""

from __future__ import annotations
from .i18n import _

import ctypes.util
import getpass
import importlib
import os
import platform
import sys
from pathlib import Path
from typing import Any

ALT_PACKAGES = {
    "pygobject": "python3-module-pygobject3",
    "gtk": "libgtk4 libgtk4-gir",
    "gstreamer": "gstreamer1.0 libgstreamer1.0-gir",
    "gstapp": "gst-plugins-base1.0 libgst-plugins1.0-gir",
    "gtk4paintablesink": "gst-plugin-gtk4",
}
DEBIAN_PACKAGES = {
    "pygobject": "python3-gi",
    "gtk": "gir1.2-gtk-4.0",
    "gstreamer": "gstreamer1.0-plugins-base gir1.2-gstreamer-1.0",
    "gstapp": "gir1.2-gst-plugins-base-1.0",
    "gtk4paintablesink": "gstreamer1.0-gtk4",
}


class DependencyError(RuntimeError):
    """Понятная ошибка отсутствующей системной зависимости."""


def package_hint(component: str) -> str:
    alt = ALT_PACKAGES.get(component, component)
    deb = DEBIAN_PACKAGES.get(component, component)
    return f"ALT Linux: {alt}; Debian/Ubuntu: {deb}"


def library_present(name: str) -> bool:
    try:
        if ctypes.util.find_library(name) is not None:
            return True
    except OSError:
        pass
    for candidate in (name, f"lib{name}.so", f"lib{name}.so.1", f"lib{name}.so.0"):
        try:
            ctypes.CDLL(candidate)
            return True
        except OSError:
            continue
    return False


def module_version(module_name: str) -> str | None:
    try:
        module = importlib.import_module(module_name)
    except Exception:  # noqa: BLE001 - проверка необязательного компонента
        return None
    version = getattr(module, "__version__", None)
    return str(version) if version is not None else _('установлен')


def os_release() -> dict[str, str]:
    result: dict[str, str] = {}
    path = Path("/etc/os-release")
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return result
    for line in lines:
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        result[key.strip()] = value
    return result


def system_info() -> dict[str, Any]:
    release = os_release()
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = os.environ.get("USER", "unknown")
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower() or "unknown"
    desktop = (
        os.environ.get("XDG_CURRENT_DESKTOP")
        or os.environ.get("DESKTOP_SESSION")
        or "unknown"
    )
    return {
        "distro": release.get("PRETTY_NAME") or release.get("NAME") or platform.system(),
        "name": release.get("NAME", platform.system()),
        "version": release.get("VERSION_ID") or release.get("VERSION") or "",
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "user": user,
        "session_type": session,
        "desktop": desktop,
        "flatpak": bool(os.environ.get("FLATPAK_ID")) or Path("/.flatpak-info").exists(),
    }


def _load_namespace(namespace: str, version: str, component: str):
    try:
        import gi
    except Exception as error:  # noqa: BLE001
        raise DependencyError(
            _('Не установлен PyGObject (модуль gi): {}. {}.').format(error, package_hint('pygobject'))
        ) from error
    try:
        gi.require_version(namespace, version)
    except Exception as error:  # noqa: BLE001
        runtime = ""
        if namespace in ("Gtk", "Gdk"):
            runtime = _(' Библиотека GTK4 ') + (_('найдена') if library_present("gtk-4") else _('не найдена')) + "."
        raise DependencyError(
            _('Недоступен GI typelib {}-{}: {}.{} Нужен пакет GIR typelib, а не только runtime-библиотека. {}.').format(namespace, version, error, runtime, package_hint(component))
        ) from error
    try:
        return importlib.import_module(f"gi.repository.{namespace}")
    except Exception as error:  # noqa: BLE001
        runtime = ""
        if namespace in ("Gtk", "Gdk"):
            runtime = _(' Библиотека GTK4 ') + (_('найдена') if library_present("gtk-4") else _('не найдена')) + "."
        raise DependencyError(
            _('Не удалось загрузить {}-{}: {}.{} {}.').format(namespace, version, error, runtime, package_hint(component))
        ) from error


def require_gtk():
    """Возвращает (Gtk, Gdk) или выбрасывает DependencyError с инструкцией."""
    gtk = _load_namespace("Gtk", "4.0", "gtk")
    gdk = _load_namespace("Gdk", "4.0", "gtk")
    return gtk, gdk


def require_gstreamer():
    gst = _load_namespace("Gst", "1.0", "gstreamer")
    gstapp = _load_namespace("GstApp", "1.0", "gstapp")
    return gst, gstapp


def require_gui_dependencies():
    """Проверяет GTK4/GDK и GStreamer до импорта приложения."""
    try:
        import gi

        _gi_version = gi.__version__
    except Exception as error:  # noqa: BLE001
        raise DependencyError(
            _('Не установлен PyGObject (модуль gi): {}. {}.').format(error, package_hint('pygobject'))
        ) from error
    gtk, gdk = require_gtk()
    gst, gstapp = require_gstreamer()
    return gtk, gdk, gst, gstapp


def display_backend(display=None) -> dict[str, Any]:
    """Определяет фактический GDK backend, не полагаясь только на переменные."""
    info: dict[str, Any] = {
        "backend": "unknown",
        "label": _('не определён'),
        "type": "",
        "xwayland": False,
        "session_type": os.environ.get("XDG_SESSION_TYPE", "").lower() or "unknown",
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "unknown",
        "gdk_backend_env": os.environ.get("GDK_BACKEND", ""),
        "display_env": os.environ.get("DISPLAY", ""),
        "wayland_env": os.environ.get("WAYLAND_DISPLAY", ""),
    }
    if display is None:
        try:
            gtk_mod = sys.modules.get("gi.repository.Gtk")
            gdk_mod = sys.modules.get("gi.repository.Gdk")
            if gdk_mod is None and gtk_mod is not None:
                gdk_mod = importlib.import_module("gi.repository.Gdk")
            if gdk_mod is not None:
                display = gdk_mod.Display.get_default()
        except Exception:  # noqa: BLE001
            display = None
    if display is None:
        info["reason"] = _('графическое соединение недоступно')
        return info
    type_name = type(display).__name__
    info["type"] = type_name
    lower = type_name.lower()
    if "wayland" in lower:
        info.update(backend="wayland", label=_('нативный Wayland'))
    elif "x11" in lower:
        info["backend"] = "x11"
        session_wayland = info["session_type"] == "wayland"
        wayland_available = bool(info["wayland_env"])
        if session_wayland or wayland_available:
            info.update(
                backend="xwayland",
                label=_('X11 через XWayland'),
                xwayland=True,
                reason=_('GDK выбрал X11 при доступной Wayland-сессии или WAYLAND_DISPLAY'),
            )
        else:
            info["label"] = _('нативный X11 (Xorg)')
    elif "broadway" in lower:
        info.update(backend="broadway", label="GTK Broadway")
    else:
        info.update(backend="other", label=type_name)
    if info["gdk_backend_env"]:
        info["warning"] = (
            _('Переменная GDK_BACKEND={} задана извне; приложение её не устанавливает.').format(info['gdk_backend_env'])
        )
    return info


def version_strings() -> dict[str, Any]:
    """Собирает версии компонентов без аварийного завершения при отсутствии зависимостей."""
    info: dict[str, Any] = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    errors: dict[str, str] = {}
    try:
        import gi

        info["pygobject"] = gi.__version__
    except Exception as error:  # noqa: BLE001
        errors["pygobject"] = str(error)
        gi = None

    if gi is not None:
        for namespace, version, key in (
            ("Gtk", "4.0", "gtk"),
            ("Gdk", "4.0", "gdk"),
            ("Gst", "1.0", "gstreamer"),
            ("GstApp", "1.0", "gstapp"),
        ):
            try:
                gi.require_version(namespace, version)
                module = importlib.import_module(f"gi.repository.{namespace}")
            except Exception as error:  # noqa: BLE001
                errors[key] = str(error)
                continue
            if key == "gtk":
                try:
                    info[key] = (
                        f"{module.get_major_version()}."
                        f"{module.get_minor_version()}."
                        f"{module.get_micro_version()}"
                    )
                except Exception:  # noqa: BLE001
                    info[key] = "unknown"
            elif key == "gdk":
                # В GTK4 версия GDK совпадает с версией GTK, отдельных
                # get_major_version()/get_minor_version() у Gdk нет.
                info[key] = info.get("gtk", "unknown")
            elif key == "gstreamer":
                try:
                    if not module.is_initialized():
                        module.init(None)
                    info[key] = ".".join(str(part) for part in module.version())
                except Exception as error:  # noqa: BLE001
                    errors[key] = str(error)
            else:
                info[key] = "available"
    info["gtk_runtime_library"] = library_present("gtk-4")
    info["gstreamer_library"] = library_present("gstreamer-1.0")
    info["errors"] = errors
    return info
