"""Локальная модель сегментации человека."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from ..utils.paths import models_dir

log = logging.getLogger(__name__)

MODEL_FILENAME = "mediapipe-selfie-segmentation.onnx"
MODEL_SHA256 = "3241ac4ad8aa35bdaf33946776db29f7c283a413aa0b0dacb9483594b4531aad"
MODEL_URL = (
    "https://huggingface.co/onnx-community/mediapipe_selfie_segmentation/"
    "resolve/main/onnx/model.onnx"
)


class ModelError(RuntimeError):
    pass


def model_path() -> Path:
    return models_dir() / MODEL_FILENAME


def verify_model(path: Path | None = None, check_hash: bool = True) -> Path:
    target = path or model_path()
    if not target.is_file():
        raise ModelError(
            f"Модель сегментации не найдена: {target}. "
            "Установите пакет данных camera-recorder-models."
        )
    if check_hash:
        digest = hashlib.sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != MODEL_SHA256:
            raise ModelError(
                f"Контрольная сумма модели не совпадает: {actual[:12]}… "
                "Файл повреждён или заменён."
            )
    return target


def model_status() -> tuple[bool, str]:
    try:
        path = verify_model()
        return True, f"модель: {path.name} ({path.stat().st_size} Б)"
    except (ModelError, OSError) as error:
        return False, str(error)
