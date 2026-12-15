"""Работа с камерами: обнаружение, режимы, V4L2-управление."""

from .device import CameraDevice
from .discovery import discover_cameras, signature
from .v4l2 import FocusCapabilities, FocusControl, VideoMode

__all__ = [
    "CameraDevice",
    "FocusCapabilities",
    "FocusControl",
    "VideoMode",
    "discover_cameras",
    "signature",
]
