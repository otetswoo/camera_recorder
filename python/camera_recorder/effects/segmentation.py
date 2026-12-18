"""Сегментация человека: OpenCV DNN или ONNX Runtime."""

from __future__ import annotations
from ..i18n import _

import logging
import time
from pathlib import Path

try:
    import numpy as np
except ImportError:  # noqa: F401 - причина показывается в диагностике
    np = None  # type: ignore[assignment]

from .models import ModelError, model_path, verify_model

log = logging.getLogger(__name__)

# ONNX-модель mediapipe-selfie-segmentation.onnx принимает фиксированный
# тензор [N, 3, 256, 256] и возвращает [N, 1, 256, 256]; менять размер входа
# нельзя без замены модели.
INPUT_SIZE = 256


class SegmentationError(RuntimeError):
    pass


def _numpy_resize(image: np.ndarray, width: int, height: int) -> np.ndarray:
    source_h, source_w = image.shape[:2]
    ys = (np.arange(height) * source_h / height).astype(np.int32)
    xs = (np.arange(width) * source_w / width).astype(np.int32)
    return image[ys][:, xs]


class PersonSegmenter:
    """Возвращает мягкую маску человека 256×256 (0..1)."""

    def __init__(self, path: Path | None = None, threads: int = 2) -> None:
        if np is None:
            raise SegmentationError(_('не установлен NumPy'))
        self.model = verify_model(path)
        self.threads = threads
        self.backend = ""
        self._cv2 = None
        self._session = None
        self._input_name = ""
        self._init_backend()

    def _init_backend(self) -> None:
        try:
            import cv2  # type: ignore

            self._cv2 = cv2
            self._net = cv2.dnn.readNetFromONNX(str(self.model))
            try:
                self._net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self._net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            except Exception:  # noqa: BLE001 - предупреждение OpenCV не критично
                pass
            self.backend = "opencv-dnn"
            return
        except ImportError:
            pass
        except Exception as error:  # noqa: BLE001
            log.warning("OpenCV DNN не смог загрузить модель: %s", error)

        try:
            import onnxruntime as ort  # type: ignore

            options = ort.SessionOptions()
            options.intra_op_num_threads = max(1, self.threads)
            options.inter_op_num_threads = 1
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            self._session = ort.InferenceSession(
                str(self.model), sess_options=options, providers=["CPUExecutionProvider"]
            )
            self._input_name = self._session.get_inputs()[0].name
            self.backend = f"onnxruntime {ort.__version__}"
            return
        except ImportError:
            pass
        except Exception as error:  # noqa: BLE001
            log.warning("ONNX Runtime не смог загрузить модель: %s", error)

        raise SegmentationError(
            _('Для размытия фона нужен OpenCV (python3-module-opencv) или ONNX Runtime, а также локальная модель.')
        )

    @property
    def available(self) -> bool:
        return bool(self.backend)

    def _resize(self, image: np.ndarray) -> np.ndarray:
        if self._cv2 is not None:
            return self._cv2.resize(image, (INPUT_SIZE, INPUT_SIZE), interpolation=self._cv2.INTER_LINEAR)
        return _numpy_resize(image, INPUT_SIZE, INPUT_SIZE)

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        resized = self._resize(frame_bgr)
        if self._cv2 is not None:
            cv2 = self._cv2
            blob = cv2.dnn.blobFromImage(
                resized,
                scalefactor=1.0 / 127.5,
                size=(INPUT_SIZE, INPUT_SIZE),
                mean=(127.5, 127.5, 127.5),
                swapRB=True,
                crop=False,
            )
            self._net.setInput(blob)
            output = self._net.forward()
        else:
            rgb = resized[:, :, ::-1].astype(np.float32)
            tensor = (rgb / 127.5 - 1.0).transpose(2, 0, 1)[None, ...]
            output = self._session.run(None, {self._input_name: tensor})[0]
        mask = np.asarray(output, dtype=np.float32)
        if mask.ndim == 4:
            mask = mask[0, 0]
        elif mask.ndim == 3:
            mask = mask[0]
        elif mask.ndim != 2:
            raise SegmentationError(_('Неожиданная форма маски: {}').format(mask.shape))
        return np.clip(mask, 0.0, 1.0)


def _probe_module(name: str):
    """Возвращает (версия, ошибка) для модуля Python."""
    try:
        module = __import__(name)
    except Exception as error:  # noqa: BLE001 - импорт может падать по разным причинам
        return None, f"{type(error).__name__}: {error}"
    return str(getattr(module, "__version__", _('версия неизвестна'))), None


def backend_diagnostics() -> dict:
    """Подробное состояние компонентов размытия для диагностики и UI."""
    model_ok = False
    model_message = ""
    model_file = str(model_path())
    try:
        path = verify_model()
        model_ok = True
        model_message = _('модель {} ({} Б)').format(path.name, path.stat().st_size)
        model_file = str(path)
    except (ModelError, OSError) as error:
        model_message = str(error)
    cv2_version, cv2_error = _probe_module("cv2")
    ort_version, ort_error = _probe_module("onnxruntime")
    numpy_version, numpy_error = _probe_module("numpy")
    backend = None
    if cv2_version:
        backend = f"OpenCV DNN {cv2_version}"
    elif ort_version:
        backend = f"ONNX Runtime {ort_version}"
    available = bool(model_ok and backend and numpy_version)
    if not model_ok:
        message = model_message
    elif not numpy_version:
        message = _('не установлен numpy ({})').format(numpy_error)
    elif backend is None:
        details = []
        if cv2_error:
            details.append(f"OpenCV: {cv2_error}")
        if ort_error:
            details.append(f"ONNX Runtime: {ort_error}")
        message = _('не установлены OpenCV и ONNX Runtime') + (f" ({'; '.join(details)})" if details else "")
    else:
        message = _('модель {}, {}').format(Path(model_file).name, backend)
    return {
        "available": available,
        "message": message,
        "model": model_file,
        "model_ok": model_ok,
        "model_message": model_message,
        "cv2": cv2_version,
        "cv2_error": cv2_error,
        "onnxruntime": ort_version,
        "onnxruntime_error": ort_error,
        "numpy": numpy_version,
        "numpy_error": numpy_error,
        "backend": backend,
    }


def backend_status() -> tuple[bool, str]:
    info = backend_diagnostics()
    return bool(info["available"]), str(info["message"])


class TimedSegmenter:
    def __init__(self, segmenter: PersonSegmenter) -> None:
        self.segmenter = segmenter
        self.last_inference_ms = 0.0

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        started = time.perf_counter()
        mask = self.segmenter.segment(frame_bgr)
        self.last_inference_ms = (time.perf_counter() - started) * 1000.0
        return mask
