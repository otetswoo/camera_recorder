from __future__ import annotations

import sys
from pathlib import Path

import pytest

from camera_recorder.effects import background_blur, segmentation
from camera_recorder.effects.models import ModelError
from camera_recorder.utils import paths


def _fake_model(tmp_path: Path) -> Path:
    path = tmp_path / "mediapipe-selfie-segmentation.onnx"
    path.write_bytes(b"onnx")
    return path


def test_available_with_opencv_and_model(monkeypatch, tmp_path):
    model = _fake_model(tmp_path)
    monkeypatch.setattr(segmentation, "verify_model", lambda *a, **k: model)
    monkeypatch.setattr(
        segmentation,
        "_probe_module",
        lambda name: {
            "cv2": ("4.10.0", None),
            "onnxruntime": ("1.18.0", None),
            "numpy": ("2.0.0", None),
        }[name],
    )
    ok, message = segmentation.backend_status()
    assert ok is True
    assert "OpenCV DNN 4.10.0" in message
    assert model.name in message


def test_available_with_onnxruntime_only(monkeypatch, tmp_path):
    model = _fake_model(tmp_path)
    monkeypatch.setattr(segmentation, "verify_model", lambda *a, **k: model)
    monkeypatch.setattr(
        segmentation,
        "_probe_module",
        lambda name: {
            "cv2": (None, "ModuleNotFoundError: cv2"),
            "onnxruntime": ("1.20.0", None),
            "numpy": ("2.0.0", None),
        }[name],
    )
    ok, message = segmentation.backend_status()
    assert ok is True
    assert "ONNX Runtime 1.20.0" in message


def test_unavailable_without_backends(monkeypatch, tmp_path):
    model = _fake_model(tmp_path)
    monkeypatch.setattr(segmentation, "verify_model", lambda *a, **k: model)
    monkeypatch.setattr(
        segmentation,
        "_probe_module",
        lambda name: {
            "cv2": (None, "ModuleNotFoundError: cv2"),
            "onnxruntime": (None, "ModuleNotFoundError: onnxruntime"),
            "numpy": ("2.0.0", None),
        }[name],
    )
    ok, message = segmentation.backend_status()
    assert ok is False
    assert "не установлены OpenCV и ONNX Runtime" in message
    assert "cv2" in message


def test_unavailable_without_model(monkeypatch):
    def missing(*_args, **_kwargs):
        raise ModelError("Модель сегментации не найдена: /tmp/missing.onnx")

    monkeypatch.setattr(segmentation, "verify_model", missing)
    monkeypatch.setattr(segmentation, "_probe_module", lambda name: ("1.0", None))
    ok, message = segmentation.backend_status()
    assert ok is False
    assert "не найдена" in message


def test_unavailable_without_numpy(monkeypatch, tmp_path):
    model = _fake_model(tmp_path)
    monkeypatch.setattr(segmentation, "verify_model", lambda *a, **k: model)
    monkeypatch.setattr(
        segmentation,
        "_probe_module",
        lambda name: {
            "cv2": ("4.10.0", None),
            "onnxruntime": (None, "ModuleNotFoundError"),
            "numpy": (None, "ModuleNotFoundError: numpy"),
        }[name],
    )
    ok, message = segmentation.backend_status()
    assert ok is False
    assert "numpy" in message


def test_blur_available_and_diagnostics(monkeypatch, tmp_path):
    model = _fake_model(tmp_path)
    monkeypatch.setattr(background_blur, "model_path", lambda: model)
    monkeypatch.setattr(
        background_blur,
        "backend_diagnostics",
        lambda: {
            "available": True,
            "message": "модель mediapipe-selfie-segmentation.onnx, OpenCV DNN 4.10.0",
        },
    )
    ok, message = background_blur.blur_available()
    assert ok is True
    assert "OpenCV DNN" in message
    info = background_blur.blur_diagnostics()
    assert info["model_path"] == str(model)


def test_ensure_vendor_path_adds_directory_and_is_idempotent(monkeypatch, tmp_path):
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    monkeypatch.setenv("CAMERA_RECORDER_VENDOR", str(vendor))
    original = list(sys.path)
    try:
        added = paths.ensure_vendor_path()
        assert vendor.resolve() in added
        assert str(vendor.resolve()) in sys.path
        again = paths.ensure_vendor_path()
        assert again == []
        assert sys.path.count(str(vendor.resolve())) == 1
    finally:
        sys.path[:] = original
