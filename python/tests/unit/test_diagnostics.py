from __future__ import annotations

from camera_recorder import diagnostics


def test_gstreamer_missing_is_reported_without_crash(monkeypatch):
    monkeypatch.setattr(diagnostics, "_gstreamer_state", lambda: (None, "нет Gst"))
    info = diagnostics._gstreamer_info({})
    assert info["status"] == "ERROR"
    assert info["hevc"]["available"] is False
    assert "GStreamer" in info["message"]


def test_format_report_handles_minimal_data():
    report = diagnostics.format_report(
        {
            "system": {"distro": "Test", "kernel": "6.0", "architecture": "x86_64"},
            "versions": {"python": "3.12", "gtk": None, "gstreamer": None},
            "statuses": {
                "graphics": diagnostics._status("ERROR", "нет GTK"),
                "cameras": diagnostics._status("NOT AVAILABLE", "нет камер"),
            },
        }
    )
    assert "== Система ==" in report
    assert "== Графическая подсистема ==" in report
    assert "нет GTK" in report
    assert "Камеры" in report
