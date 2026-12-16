from __future__ import annotations

import pytest

from camera_recorder import compat


class GdkWaylandDisplay:
    pass


class GdkX11Display:
    pass


class GdkBroadwayDisplay:
    pass


def test_display_backend_detects_native_wayland(monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.delenv("GDK_BACKEND", raising=False)
    info = compat.display_backend(GdkWaylandDisplay())
    assert info["backend"] == "wayland"
    assert info["xwayland"] is False
    assert "Wayland" in info["label"]
    assert "warning" not in info


def test_display_backend_detects_native_x11(monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("GDK_BACKEND", raising=False)
    info = compat.display_backend(GdkX11Display())
    assert info["backend"] == "x11"
    assert info["xwayland"] is False
    assert "X11" in info["label"]


def test_display_backend_detects_xwayland(monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")
    info = compat.display_backend(GdkX11Display())
    assert info["backend"] == "xwayland"
    assert info["xwayland"] is True
    assert "XWayland" in info["label"]


def test_display_backend_warns_about_external_gdk_backend(monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    monkeypatch.setenv("GDK_BACKEND", "x11")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    info = compat.display_backend(GdkX11Display())
    assert "GDK_BACKEND=x11" in info.get("warning", "")


def test_display_backend_without_display(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "gi.repository.Gdk", None)
    info = compat.display_backend(None)
    assert info["backend"] == "unknown"
    assert info["xwayland"] is False


def test_missing_gi_namespace_has_install_hint():
    pytest.importorskip("gi")
    with pytest.raises(compat.DependencyError) as error:
        compat._load_namespace("CameraRecorderMissingNamespace", "1.0", "gtk")
    message = str(error.value)
    assert "typelib" in message
    assert "libgtk4-gir" in message
    assert "gir1.2-gtk-4.0" in message


def test_system_info_has_expected_fields():
    info = compat.system_info()
    for key in ("distro", "kernel", "architecture", "user", "session_type", "desktop"):
        assert key in info
        assert isinstance(info[key], str)
