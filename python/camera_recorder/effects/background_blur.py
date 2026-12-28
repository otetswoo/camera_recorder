"""Размытие фона в отдельном потоке между appsink и appsrc."""

from __future__ import annotations
from ..i18n import _

import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

try:
    import numpy as np
except ImportError:  # noqa: F401 - причина показывается в диагностике
    np = None  # type: ignore[assignment]

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import Gst, GstApp  # noqa: E402,F401

from .models import ModelError, model_path
from .segmentation import (
    INPUT_SIZE,
    PersonSegmenter,
    SegmentationError,
    TimedSegmenter,
    backend_diagnostics,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class _QualityProfile:
    reuse: int
    mask_scale: float
    blur_scale: float
    ema_alpha: float
    mask_erode: int
    feather_scale: float


_PROFILES: dict[str, _QualityProfile] = {
    # Высокое качество: маска и размытие в полном разрешении, каждый кадр.
    "high": _QualityProfile(
        reuse=1,
        mask_scale=1.0,
        blur_scale=1.0,
        ema_alpha=0.75,
        mask_erode=1,
        feather_scale=0.9,
    ),
    # Баланс: половина разрешения маски и фона, обновление через кадр.
    "balanced": _QualityProfile(
        reuse=2,
        mask_scale=0.5,
        blur_scale=0.5,
        ema_alpha=0.65,
        mask_erode=1,
        feather_scale=1.0,
    ),
    # Производительность: четверть разрешения, редкое обновление маски.
    "performance": _QualityProfile(
        reuse=4,
        mask_scale=0.25,
        blur_scale=0.25,
        ema_alpha=0.5,
        mask_erode=0,
        feather_scale=1.3,
    ),
}


@dataclass(frozen=True)
class BlurSettings:
    strength: int = 50
    quality: str = "balanced"
    softness: int = 50

    @property
    def _profile(self) -> _QualityProfile:
        return _PROFILES.get(self.quality, _PROFILES["balanced"])

    @property
    def reuse(self) -> int:
        """Интервал обновления маски в кадрах."""
        return self._profile.reuse

    @property
    def input_size(self) -> int:
        """Размер входа модели сегментации.

        ONNX-модель mediapipe-selfie-segmentation.onnx имеет фиксированный
        тензор [N, 3, 256, 256], поэтому размер входа не зависит от режима.
        Различаются разрешение обработки маски и частота её обновления.
        """
        return INPUT_SIZE

    @property
    def mask_scale(self) -> float:
        """Доля от разрешения кадра для смягчения границы маски."""
        return self._profile.mask_scale

    @property
    def blur_scale(self) -> float:
        """Доля от разрешения кадра для размытия фона."""
        return self._profile.blur_scale

    @property
    def ema_alpha(self) -> float:
        """Вес свежей маски во временном сглаживании."""
        return self._profile.ema_alpha

    @property
    def mask_erode(self) -> int:
        """Число итераций сужения маски перед размытием границы."""
        return self._profile.mask_erode

    @property
    def feather_scale(self) -> float:
        """Множитель ширины размытой границы маски."""
        return self._profile.feather_scale

    @property
    def enabled(self) -> bool:
        return self.strength > 0


def blur_diagnostics() -> dict:
    info = backend_diagnostics()
    try:
        info["model_path"] = str(model_path())
    except OSError as error:
        info["model_path"] = str(error)
        info["available"] = False
        info["message"] = str(error)
    return info


def blur_available() -> tuple[bool, str]:
    info = blur_diagnostics()
    return bool(info["available"]), str(info["message"])


def soften_mask(
    mask: "np.ndarray",
    width: int,
    height: int,
    softness: int = 50,
    *,
    scale: float = 1.0,
    erode: int = 1,
    feather: float = 1.0,
) -> "np.ndarray":
    """Готовит маску для смешивания: убирает ореол и смягчает границу.

    Маска сегментатора имеет размер 256×256. Сначала она масштабируется к
    рабочему разрешению (доля ``scale`` от кадра), затем слегка сужается,
    чтобы фон у контура человека не оставался резким, и размывается. Итоговая
    маска возвращается в разрешении кадра. Уменьшение ``scale`` снижает
    стоимость обработки границы и делает её мягче.
    """
    import cv2

    width = max(1, int(width))
    height = max(1, int(height))
    scale = max(0.1, min(1.0, float(scale)))
    work_width = max(1, int(round(width * scale)))
    work_height = max(1, int(round(height * scale)))
    interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    resized = cv2.resize(
        np.asarray(mask, dtype=np.float32),
        (work_width, work_height),
        interpolation=interpolation,
    )
    resized = np.clip(resized, 0.0, 1.0)
    iterations = max(0, min(3, int(erode)))
    if iterations:
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        narrowed = cv2.erode(resized, kernel, iterations=iterations)
    else:
        narrowed = resized
    frame_scale = max(0.7, min(1.5, min(width, height) / 720.0))
    sigma = max(0.6, min(6.0, (0.7 + max(0.0, min(100.0, softness)) / 100.0 * 4.3) * frame_scale))
    sigma = max(0.3, min(12.0, sigma * scale * max(0.5, min(2.0, float(feather)))))
    feathered = cv2.GaussianBlur(narrowed, (0, 0), sigma)
    # Небольшой сдвиг убирает остаточный ореол на границе, сохраняя центр
    # маски полностью непрозрачным.
    feathered = np.clip((feathered - 0.005) / 0.995, 0.0, 1.0)
    if work_width != width or work_height != height:
        feathered = cv2.resize(feathered, (width, height), interpolation=cv2.INTER_LINEAR)
        feathered = np.clip(feathered, 0.0, 1.0)
    return feathered.astype(np.float32)


def blur_frame(frame: "np.ndarray", sigma: float, scale: float = 1.0) -> "np.ndarray":
    """Размывает кадр; при ``scale`` < 1 работает в уменьшенном разрешении."""
    import cv2

    scale = max(0.1, min(1.0, float(scale)))
    if scale >= 1.0:
        return cv2.GaussianBlur(frame, (0, 0), sigma)
    height, width = frame.shape[:2]
    small_width = max(1, int(round(width * scale)))
    small_height = max(1, int(round(height * scale)))
    small = cv2.resize(frame, (small_width, small_height), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), max(0.3, sigma * scale))
    return cv2.resize(small, (width, height), interpolation=cv2.INTER_LINEAR)


def blend_with_mask(frame: "np.ndarray", blurred: "np.ndarray", mask: "np.ndarray") -> "np.ndarray":
    """result = foreground * mask + blurred * (1 - mask).

    OpenCV blendLinear выполняет то же смешивание нативно и заметно быстрее
    покадрового пересчёта в numpy; numpy-вариант оставлен как переносимый
    резерв для сборок без blendLinear.
    """
    import cv2

    weights = np.asarray(mask, dtype=np.float32)
    if hasattr(cv2, "blendLinear"):
        return cv2.blendLinear(frame, blurred, weights, 1.0 - weights)
    mask3 = weights[..., None]
    foreground = np.asarray(frame, dtype=np.float32)
    background = np.asarray(blurred, dtype=np.float32)
    result = foreground * mask3 + background * (1.0 - mask3)
    return np.clip(result, 0.0, 255.0).astype(np.uint8)


class BlurProcessor:
    def __init__(self, settings: BlurSettings, path=None, threads: int = 2) -> None:
        if np is None:
            raise SegmentationError(
                _('Для размытия фона не установлен numpy (python3-module-numpy).')
            )
        try:
            import cv2  # type: ignore
        except Exception as error:  # noqa: BLE001 - сообщаем реальную причину импорта
            raise SegmentationError(
                _('Для размытия фона установите OpenCV (python3-module-opencv) или проверьте его зависимости: {}: {}').format(type(error).__name__, error)
            ) from error
        self.cv2 = cv2
        self.settings = settings
        cv2.setNumThreads(max(1, threads))
        self.segmenter = TimedSegmenter(PersonSegmenter(path, threads=threads))
        self._mask: np.ndarray | None = None
        self._ema: np.ndarray | None = None
        self._soft_mask: np.ndarray | None = None
        self._soft_mask_key: tuple | None = None
        self._counter = 0
        self._force_update = True
        self.last_frame_ms = 0.0
        self.last_mask_ms = 0.0
        self.last_blur_ms = 0.0
        self.last_blend_ms = 0.0
        self.last_mask_coverage = 0.0
        self._debug_saved = 0
        self._debug_dir = os.environ.get("CAMERA_RECORDER_BLUR_DEBUG_DIR")

    @property
    def backend(self) -> str:
        return self.segmenter.segmenter.backend

    def update_settings(self, settings: BlurSettings) -> None:
        if settings.quality != self.settings.quality:
            self._force_update = True
            self._soft_mask = None
            self._soft_mask_key = None
        self.settings = settings

    def process(self, frame: np.ndarray) -> np.ndarray:
        started = time.perf_counter()
        height, width = frame.shape[:2]
        settings = self.settings
        self._counter += 1
        mask_updated = False
        if (
            self._mask is None
            or self._force_update
            or self._counter % settings.reuse == 0
        ):
            fresh = np.asarray(self.segmenter.segment(frame), dtype=np.float32)
            if self._ema is None or self._ema.shape != fresh.shape:
                self._ema = fresh
            else:
                # Временное сглаживание с весом свежей маски из профиля режима.
                alpha = settings.ema_alpha
                self._ema = alpha * fresh + (1.0 - alpha) * self._ema
            self._mask = self._ema
            self._force_update = False
            mask_updated = True

        if settings.strength <= 0:
            return frame

        raw_mask = np.asarray(self._mask, dtype=np.float32)
        mask_key = (
            width,
            height,
            float(settings.softness),
            float(settings.mask_scale),
            int(settings.mask_erode),
            float(settings.feather_scale),
        )
        if mask_updated or self._soft_mask is None or self._soft_mask_key != mask_key:
            mask_started = time.perf_counter()
            self._soft_mask = soften_mask(
                raw_mask,
                width,
                height,
                settings.softness,
                scale=settings.mask_scale,
                erode=settings.mask_erode,
                feather=settings.feather_scale,
            )
            self._soft_mask_key = mask_key
            self.last_mask_ms = (time.perf_counter() - mask_started) * 1000.0
        else:
            self.last_mask_ms = 0.0
        mask = self._soft_mask
        coverage = float(mask.mean())
        self.last_mask_coverage = coverage
        if coverage < 0.01 or float(mask.max()) < 0.05:
            self.last_frame_ms = (time.perf_counter() - started) * 1000.0
            return frame

        blur_started = time.perf_counter()
        base_sigma = 2.5 + max(0, min(100, settings.strength)) * 0.18
        sigma = base_sigma * max(0.7, min(1.5, min(width, height) / 720.0))
        blurred = blur_frame(frame, sigma, settings.blur_scale)
        self.last_blur_ms = (time.perf_counter() - blur_started) * 1000.0

        blend_started = time.perf_counter()
        result = blend_with_mask(frame, blurred, mask)
        self.last_blend_ms = (time.perf_counter() - blend_started) * 1000.0

        if self._debug_dir and self._debug_saved < 3:
            self._save_debug(raw_mask, mask, blurred, frame, result)
        self.last_frame_ms = (time.perf_counter() - started) * 1000.0
        return result

    def _save_debug(self, raw_mask, mask, blurred, frame, result) -> None:
        try:
            directory = Path(self._debug_dir)
            directory.mkdir(parents=True, exist_ok=True)
            index = self._debug_saved + 1
            cv2 = self.cv2
            cv2.imwrite(str(directory / f"{index:02d}-frame.png"), frame)
            cv2.imwrite(str(directory / f"{index:02d}-mask-raw.png"), (raw_mask * 255).astype(np.uint8))
            cv2.imwrite(str(directory / f"{index:02d}-mask.png"), (mask * 255).astype(np.uint8))
            cv2.imwrite(str(directory / f"{index:02d}-blurred.png"), blurred)
            cv2.imwrite(str(directory / f"{index:02d}-result.png"), result)
            self._debug_saved = index
        except Exception as error:  # noqa: BLE001 - отладка не должна ломать поток
            log.debug("не удалось сохранить кадры размытия: %s", error)


class BackgroundBlurWorker(threading.Thread):
    """Забирает BGR-кадры из appsink и отдаёт обработанные в appsrc."""

    def __init__(
        self,
        appsink: Gst.Element,
        appsrc: Gst.Element,
        width: int,
        height: int,
        fps: int,
        settings: BlurSettings,
    ) -> None:
        super().__init__(name="camera-blur", daemon=True)
        self.appsink = appsink
        self.appsrc = appsrc
        self.width = width
        self.height = height
        self.fps = fps
        self.settings = settings
        self.error: str | None = None
        self._stop_event = threading.Event()
        self._processor: BlurProcessor | None = None
        self._frames = 0
        self._started_at = time.monotonic()
        self._stats_lock = threading.Lock()
        self._stats: dict[str, float | int | str] = {}

    def run(self) -> None:  # noqa: D401 - поток
        try:
            self._processor = BlurProcessor(self.settings)
        except (SegmentationError, ModelError, OSError) as error:
            self.error = str(error)
            log.error("размытие недоступно: %s", error)
            try:
                self.appsrc.end_of_stream()
            except Exception:
                pass
            return

        log.info("размытие запущено: %s", self._processor.backend)
        try:
            while not self._stop_event.is_set():
                sample = self.appsink.try_pull_sample(100 * Gst.MSECOND)
                if sample is None:
                    continue
                buffer = sample.get_buffer()
                if buffer is None:
                    continue
                pts = buffer.pts
                dts = buffer.dts
                duration = buffer.duration
                success, info = buffer.map(Gst.MapFlags.READ)
                if not success:
                    continue
                try:
                    frame = np.frombuffer(info.data, dtype=np.uint8)
                    expected = self.width * self.height * 3
                    if frame.size != expected:
                        log.warning(
                            "неожиданный размер кадра размытия: %d вместо %d",
                            frame.size,
                            expected,
                        )
                        continue
                    frame = frame.reshape(self.height, self.width, 3).copy()
                finally:
                    buffer.unmap(info)

                processed = self._processor.process(frame)
                output = Gst.Buffer.new_wrapped(processed.tobytes())
                if pts != Gst.CLOCK_TIME_NONE:
                    output.pts = pts
                if dts != Gst.CLOCK_TIME_NONE:
                    output.dts = dts
                if duration != Gst.CLOCK_TIME_NONE:
                    output.duration = duration
                elif self.fps > 0:
                    output.duration = Gst.SECOND // self.fps
                flow = self.appsrc.push_buffer(output)
                if flow != Gst.FlowReturn.OK:
                    log.debug("appsrc вернул %s", flow)
                self._frames += 1
                elapsed = max(0.001, time.monotonic() - self._started_at)
                with self._stats_lock:
                    self._stats = {
                        "frames": self._frames,
                        "fps": round(self._frames / elapsed, 1),
                        "frame_ms": round(self._processor.last_frame_ms, 2),
                        "inference_ms": round(self._processor.segmenter.last_inference_ms, 2),
                        "mask_ms": round(self._processor.last_mask_ms, 2),
                        "blur_ms": round(self._processor.last_blur_ms, 2),
                        "blend_ms": round(self._processor.last_blend_ms, 2),
                        "coverage": round(self._processor.last_mask_coverage, 3),
                        "reuse": self.settings.reuse,
                        "quality": self.settings.quality,
                        "mask_scale": self.settings.mask_scale,
                        "blur_scale": self.settings.blur_scale,
                        "backend": self._processor.backend,
                    }
        except Exception as error:  # noqa: BLE001 - поток не должен убивать приложение
            self.error = str(error)
            log.exception("поток размытия остановился: %s", error)
        finally:
            try:
                self.appsrc.end_of_stream()
            except Exception:
                pass
            log.info("размытие остановлено, кадров: %d", self._frames)

    def update_settings(self, settings: BlurSettings) -> None:
        self.settings = settings
        if self._processor is not None:
            self._processor.update_settings(settings)

    def stop(self, timeout: float = 2.0) -> None:
        self._stop_event.set()
        self.join(timeout)
        if self.is_alive():
            log.warning("поток размытия не завершился за %.1f с", timeout)

    @property
    def stats(self) -> dict[str, float | int | str]:
        with self._stats_lock:
            return dict(self._stats)
