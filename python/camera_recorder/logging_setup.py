"""Настройка журналирования приложения."""

from __future__ import annotations
from .i18n import _

import logging
import logging.handlers
import sys
from pathlib import Path

from .utils.paths import ensure_dir, log_dir


def setup_logging(debug: bool = False, console: bool = True) -> Path:
    """Настраивает файл и консоль. Возвращает путь к журналу."""
    directory = ensure_dir(log_dir())
    path = directory / "camera-recorder.log"

    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    if console:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(formatter)
        root.addHandler(stream)

    logging.getLogger("camera_recorder").info(_('Camera Recorder запускается'))
    return path
