from __future__ import annotations

import threading
import time

import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib

from camera_recorder.camera import v4l2
from camera_recorder.config import StoredFocus
from camera_recorder.camera.focus_worker import FocusWorker
from camera_recorder.camera.v4l2 import FocusCapabilities, FocusControl


def auto_control(value: int, **kwargs) -> FocusControl:
    return FocusControl(
        id=v4l2.V4L2_CID_FOCUS_AUTO,
        name="Auto",
        kind=2,
        minimum=0,
        maximum=1,
        step=1,
        default_value=1,
        flags=0,
        value=value,
    )


def test_read_runs_in_worker_and_delivers_to_main_loop(monkeypatch):
    capabilities = FocusCapabilities(error=None)
    worker_threads = []

    def fake_capabilities(path):
        worker_threads.append(threading.get_ident())
        return capabilities

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    worker = FocusWorker("/dev/fake")
    received = {}
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(3000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        received["result"] = result
        received["error"] = error
        received["callback_thread"] = threading.get_ident()
        loop.quit()

    worker.read(callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert received["result"] is capabilities
    assert received["error"] is None
    assert received["callback_thread"] == threading.get_ident()
    assert worker_threads and worker_threads[0] != threading.get_ident()


def test_rapid_toggles_finish_with_last_request(monkeypatch):
    state = {"auto": False}
    calls = []

    def fake_capabilities(path):
        return FocusCapabilities(auto=auto_control(1 if state["auto"] else 0))

    def fake_set_auto(path, enabled):
        calls.append(enabled)
        time.sleep(0.05)
        state["auto"] = enabled

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    monkeypatch.setattr(v4l2, "set_auto_focus", fake_set_auto)
    worker = FocusWorker("/dev/fake")
    callbacks = []
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(4000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        callbacks.append((result, error))
        if result is not None and result.auto_enabled is False:
            loop.quit()

    worker.set_auto(True, callback)
    worker.set_auto(False, callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert calls[-1] is False
    assert callbacks
    result, error = callbacks[-1]
    assert error is None
    assert result.auto_enabled is False


def test_timeout_reports_error_without_blocking_main_loop(monkeypatch):
    def fake_set_auto(path, enabled):
        time.sleep(1.5)

    monkeypatch.setattr(
        v4l2,
        "focus_capabilities",
        lambda path: FocusCapabilities(auto=auto_control(1)),
    )
    monkeypatch.setattr(v4l2, "set_auto_focus", fake_set_auto)
    worker = FocusWorker("/dev/fake", timeout=0.25)
    received = {}
    ticks = []
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(3000, lambda: (loop.quit(), False)[1])
    GLib.timeout_add(50, lambda: (ticks.append(time.monotonic()), True)[1])

    def callback(result, error):
        received["error"] = error
        received["at"] = time.monotonic()
        loop.quit()

    started = time.monotonic()
    worker.set_auto(False, callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert "at" in received
    assert received["error"] is not None
    assert "не ответила" in str(received["error"])
    assert received["at"] - started < 1.0
    assert ticks, "главный цикл должен продолжать работать во время ioctl"


def test_close_drops_pending_callbacks(monkeypatch):
    def fake_set_auto(path, enabled):
        time.sleep(0.3)

    monkeypatch.setattr(
        v4l2,
        "focus_capabilities",
        lambda path: FocusCapabilities(auto=auto_control(1)),
    )
    monkeypatch.setattr(v4l2, "set_auto_focus", fake_set_auto)
    worker = FocusWorker("/dev/fake", timeout=5.0)
    called = []
    worker.set_auto(False, lambda result, error: called.append((result, error)))
    worker.close()

    loop = GLib.MainLoop()
    GLib.timeout_add(700, lambda: (loop.quit(), False)[1])
    loop.run()

    assert called == []


def _manual_control(value: int, minimum: int = 20, maximum: int = 800) -> FocusControl:
    return FocusControl(
        id=v4l2.V4L2_CID_FOCUS_ABSOLUTE,
        name="Focus, Absolute",
        kind=1,
        minimum=minimum,
        maximum=maximum,
        step=1,
        default_value=minimum,
        flags=0,
        value=value,
    )


def test_manual_value_is_applied_and_read_back(monkeypatch):
    state = {"auto": 1, "value": 387}
    calls = []

    def fake_capabilities(path):
        return FocusCapabilities(
            auto=auto_control(state["auto"]),
            absolute=_manual_control(state["value"]),
        )

    def fake_set_auto(path, enabled):
        state["auto"] = 1 if enabled else 0

    def fake_set_absolute(path, value):
        calls.append(value)
        state["value"] = value

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    monkeypatch.setattr(v4l2, "set_auto_focus", fake_set_auto)
    monkeypatch.setattr(v4l2, "set_absolute_focus", fake_set_absolute)
    worker = FocusWorker("/dev/fake")
    received = {}
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(3000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        received["result"] = result
        received["error"] = error
        loop.quit()

    worker.set_manual_value(400, callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert received["error"] is None
    assert calls == [400]
    assert state["auto"] == 0
    assert received["result"].absolute_value == 400


def test_last_manual_value_wins_over_inflight_request(monkeypatch):
    state = {"auto": 1, "value": 387}
    calls = []

    def fake_capabilities(path):
        return FocusCapabilities(
            auto=auto_control(state["auto"]),
            absolute=_manual_control(state["value"]),
        )

    def fake_set_auto(path, enabled):
        state["auto"] = 1 if enabled else 0

    def fake_set_absolute(path, value):
        calls.append(value)
        time.sleep(0.08)
        state["value"] = value

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    monkeypatch.setattr(v4l2, "set_auto_focus", fake_set_auto)
    monkeypatch.setattr(v4l2, "set_absolute_focus", fake_set_absolute)
    worker = FocusWorker("/dev/fake")
    callbacks = []
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(4000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        callbacks.append((result, error))
        if result is not None and result.absolute_value == 800:
            loop.quit()

    worker.set_manual_value(100, callback)
    time.sleep(0.02)
    worker.set_manual_value(800, callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert calls[-1] == 800
    assert state["value"] == 800
    assert len(callbacks) == 1
    result, error = callbacks[-1]
    assert error is None
    assert result.absolute_value == 800


def test_manual_value_is_clamped_and_aligned_to_range(monkeypatch):
    state = {"auto": 1, "value": 387}
    calls = []

    def fake_capabilities(path):
        return FocusCapabilities(
            auto=auto_control(state["auto"]),
            absolute=_manual_control(state["value"], minimum=20, maximum=800),
        )

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    monkeypatch.setattr(v4l2, "set_auto_focus", lambda path, enabled: None)
    monkeypatch.setattr(v4l2, "set_absolute_focus", lambda path, value: (calls.append(value), state.update(value=value)))
    worker = FocusWorker("/dev/fake")
    received = {}
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(3000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        received["result"] = result
        received["error"] = error
        loop.quit()

    worker.set_manual_value(5000, callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert received["error"] is None
    assert calls == [800]
    assert received["result"].absolute_value == 800


def test_apply_with_auto_enabled_does_not_touch_absolute(monkeypatch):
    calls = []

    def fake_capabilities(path):
        return FocusCapabilities(
            auto=auto_control(1),
            absolute=_manual_control(300),
        )

    monkeypatch.setattr(v4l2, "focus_capabilities", fake_capabilities)
    monkeypatch.setattr(v4l2, "set_auto_focus", lambda path, enabled: calls.append(("auto", enabled)))
    monkeypatch.setattr(v4l2, "set_absolute_focus", lambda path, value: calls.append(("absolute", value)))
    worker = FocusWorker("/dev/fake")
    received = {}
    loop = GLib.MainLoop()
    timer = GLib.timeout_add(3000, lambda: (loop.quit(), False)[1])

    def callback(result, error):
        received["result"] = result
        received["error"] = error
        loop.quit()

    worker.apply(StoredFocus(auto=True, absolute=400), callback)
    loop.run()
    GLib.source_remove(timer)
    worker.close()

    assert received["error"] is None
    assert calls == [("auto", True)]
