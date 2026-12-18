"""Общие настройки pytest."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def has_display() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))


@pytest.fixture(scope="session")
def hardware_enabled() -> bool:
    return os.environ.get("CAMERA_RECORDER_HW") == "1"

from camera_recorder.utils.paths import ensure_vendor_path  # noqa: E402

ensure_vendor_path()


@pytest.fixture(autouse=True)
def _reset_language():
    from camera_recorder import i18n

    i18n.set_language("auto")
    try:
        yield
    finally:
        i18n.set_language("auto")
