from __future__ import annotations

from types import SimpleNamespace

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

import camera_recorder.ui.main_window as main_window


class FakeToplevel:
    def __init__(self) -> None:
        self.calls = []

    def begin_move(self, device, button, x, y, timestamp) -> None:
        self.calls.append((device, button, x, y, timestamp))


class FakeGesture:
    def __init__(self) -> None:
        self.state = None
        self.device = object()

    def get_current_event_device(self):
        return self.device

    def get_current_event_time(self) -> int:
        return 4242

    def set_state(self, state) -> None:
        self.state = state


class Stub:
    def __init__(self, allowed: bool) -> None:
        self.allowed = allowed
        self.surface = FakeToplevel()

    def _can_start_minimal_move(self, x, y) -> bool:
        return self.allowed

    def get_surface(self):
        return self.surface


def test_move_handler_calls_gdk_begin_move(monkeypatch):
    monkeypatch.setattr(main_window, "Gdk", SimpleNamespace(Toplevel=FakeToplevel))
    stub = Stub(True)
    gesture = FakeGesture()
    main_window.MainWindow._on_move_pressed(stub, gesture, 1, 120.0, 80.0)
    assert len(stub.surface.calls) == 1
    _device, button, x, y, timestamp = stub.surface.calls[0]
    assert button == 1
    assert (x, y) == (120.0, 80.0)
    assert timestamp == 4242
    assert gesture.state == Gtk.EventSequenceState.CLAIMED


def test_move_handler_does_nothing_over_interactive_area(monkeypatch):
    monkeypatch.setattr(main_window, "Gdk", SimpleNamespace(Toplevel=FakeToplevel))
    stub = Stub(False)
    gesture = FakeGesture()
    main_window.MainWindow._on_move_pressed(stub, gesture, 1, 120.0, 80.0)
    assert stub.surface.calls == []
    assert gesture.state is None
