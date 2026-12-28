"""Полный pipeline записи: захват, предпросмотр, звук и MP4 в одном графе."""

from __future__ import annotations
from ..i18n import _

import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import GLib, Gst, GstApp  # noqa: E402,F401

try:
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk  # noqa: E402
except (ImportError, ValueError):  # pragma: no cover
    Gdk = None

from ..audio.devices import AudioDevice
from ..audio.recording import AudioBranch, build_audio_branch
from ..camera.device import CameraDevice
from ..camera.screen import create_screen_capture
from ..effects.background_blur import BackgroundBlurWorker, BlurSettings
from ..utils.paths import (
    free_space_bytes,
    human_bytes,
    part_path_for,
    recording_file_name,
    unique_path,
)
from .dual import attach_dual_compositor
from .encoders import EncoderInfo, clamp_bitrate, container_spec, set_encoder_bitrate
from .pipeline import (
    ActualMode,
    PipelineError,
    actual_matches_plan,
    add_all,
    caps,
    capture_caps_string,
    ensure_gst,
    make,
    parse_negotiated_caps,
)
from .profiles import ModePlan

log = logging.getLogger(__name__)

MIN_FREE_SPACE = 200 * 1024 * 1024
FINALIZE_TIMEOUT = 15.0


class RecordingPipelineError(RuntimeError):
    pass


@dataclass
class SessionOptions:
    encoder: EncoderInfo
    bitrate_kbps: int
    output_dir: Path
    audio_device: AudioDevice | None = None
    audio_gain: int = 100
    blur: BlurSettings | None = None
    container: str = "mp4"
    audio_codec: str = "aac"
    audio_bitrate_kbps: int = 128
    front_camera: CameraDevice | None = None
    front_mask: str = "none"
    front_mask_position: str | None = None
    front_mask_size: int | None = None
    front_blur: BlurSettings | None = None
    front_width: int | None = None
    front_height: int | None = None
    front_fps: int | None = None
    screen_restore_token: str | None = None


class RecordingPipeline:
    """Собирает весь граф до PLAYING: так mp4mux получает caps обеих ветвей."""

    def __init__(
        self,
        camera: CameraDevice,
        mode: ModePlan,
        options: SessionOptions,
        *,
        test_pattern: bool = False,
        on_error=None,
    ) -> None:
        ensure_gst()
        self.camera = camera
        self.mode = mode
        self.options = options
        self.test_pattern = test_pattern
        self.on_error = on_error
        self.level_callback = None
        self.worker: BackgroundBlurWorker | None = None
        self.front_worker: BackgroundBlurWorker | None = None
        self._is_screen = bool(getattr(camera, "is_screen", False)) and not test_pattern
        self.screen_capture = None
        self.dual = None
        self.front_camera = options.front_camera
        self.audio: AudioBranch | None = None
        self.audio_active = False
        self.audio_error: str | None = None
        self._stopping = False
        self._bus = None
        self._eos_event = threading.Event()
        self._bus_error: str | None = None
        self._bus_lock = threading.Lock()
        self._paintable = None
        self._texture = None
        self.preview_sink = None
        self.capture_caps = None
        self.actual_mode: ActualMode | None = None
        self.negotiated_caps_text: str | None = None
        self.mux_name = "mp4mux"
        self._started = 0.0
        self.pipeline = Gst.Pipeline.new("camera-recording")
        self.output_dir = options.output_dir.expanduser()
        self._prepare_output()
        self.bitrate = clamp_bitrate(options.encoder.factory, options.bitrate_kbps)
        try:
            self._build()
        except Exception:
            self.pipeline.set_state(Gst.State.NULL)
            self._close_screen_captures()
            raise

    def _prepare_output(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        free = free_space_bytes(self.output_dir)
        if free is not None and free < MIN_FREE_SPACE:
            raise RecordingPipelineError(
                _('Недостаточно свободного места в {}: доступно {}').format(self.output_dir, human_bytes(free))
            )
        extension = container_spec(self.options.container).extension
        self.final_path = unique_path(self.output_dir, recording_file_name(extension=extension))
        self.part_path = part_path_for(self.final_path)

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        elements: list[Gst.Element] = []
        if self._is_screen:
            self.screen_capture = create_screen_capture(
                self.mode,
                prefix="record-screen-",
                name_prefix="camera",
                restore_token=self.options.screen_restore_token,
            )
            elements.extend(self.screen_capture.elements)
            self.capture_caps = self.screen_capture.output
        else:
            if self.test_pattern:
                source = make("videotestsrc", "camera-source", is_live=True, pattern="smpte")
            else:
                source = make("v4l2src", "camera-source", device=self.camera.path, do_timestamp=True)
            elements.append(source)
            self.capture_caps = make(
                "capsfilter",
                "capture-caps",
                caps=caps(
                    capture_caps_string(
                        self.mode.width,
                        self.mode.height,
                        self.mode.capture_fps,
                        getattr(self.mode, "format", ""),
                        self.mode.mjpeg,
                    )
                ),
            )
            elements.append(self.capture_caps)
            if self.mode.mjpeg:
                elements.append(make("jpegdec", "jpeg-decoder"))
            elements.append(make("videoconvert", "capture-convert"))
            if self.mode.target_fps != self.mode.capture_fps:
                elements.append(make("videorate", "capture-rate"))
                elements.append(
                    make(
                        "capsfilter",
                        "capture-rate-caps",
                        caps=caps(f"video/x-raw,framerate={self.mode.target_fps}/1"),
                    )
                )

        if self.options.blur is not None and self.options.blur.enabled:
            appsink = make(
                "appsink",
                "blur-sink",
                emit_signals=False,
                max_buffers=2,
                drop=True,
                sync=False,
                caps=caps(
                    f"video/x-raw,format=BGR,width={self.mode.width},"
                    f"height={self.mode.height},framerate={self.mode.target_fps}/1"
                ),
            )
            elements.append(appsink)
            add_all(self.pipeline, elements)
            self._link(elements)
            appsrc = make(
                "appsrc",
                "blur-src",
                is_live=True,
                format=Gst.Format.TIME,
                do_timestamp=False,
                block=False,
                max_bytes=self.mode.width * self.mode.height * 3 * 2,
                caps=caps(
                    f"video/x-raw,format=BGR,width={self.mode.width},"
                    f"height={self.mode.height},framerate={self.mode.target_fps}/1"
                ),
            )
            tee = make("tee", "camera-tee")
            tee_elements = [
                appsrc,
                make("videoconvert", "blur-convert"),
                make("videorate", "blur-rate"),
                make(
                    "capsfilter",
                    "blur-rate-caps",
                    caps=caps(
                        f"video/x-raw,format=BGR,width={self.mode.width},"
                        f"height={self.mode.height},framerate={self.mode.target_fps}/1"
                    ),
                ),
                tee,
            ]
            add_all(self.pipeline, tee_elements)
            self._link(tee_elements)
            self.worker = BackgroundBlurWorker(
                appsink,
                appsrc,
                self.mode.width,
                self.mode.height,
                self.mode.target_fps,
                self.options.blur,
            )
        else:
            tee = make("tee", "camera-tee")
            elements.append(tee)
            add_all(self.pipeline, elements)
            self._link(elements)
        self.tee = tee

        output_tee = self.tee
        if self.options.front_camera is not None:
            if (
                self.options.front_camera.id == self.camera.id
                or self.options.front_camera.path == self.camera.path
            ):
                raise RecordingPipelineError(
                    _('Основная и фронтальная камеры должны быть разными устройствами')
                )
            self.dual = attach_dual_compositor(
                self.pipeline,
                self.tee,
                self.mode.width,
                self.mode.height,
                self.mode.target_fps,
                self.options.front_camera,
                self.options.front_mask,
                test_pattern=self.test_pattern,
                prefix="record-dual-",
                front_blur=self.options.front_blur,
                front_restore_token=self.options.screen_restore_token,
                front_mask_position=self.options.front_mask_position,
                front_mask_size=self.options.front_mask_size,
                front_width=self.options.front_width,
                front_height=self.options.front_height,
                front_fps=self.options.front_fps,
                compact_front=bool(getattr(self.camera, "is_screen", False)),
            )
            self.front_worker = self.dual.front_worker
            output_tee = self.dual.output_tee

        # --- предпросмотр ------------------------------------------------
        preview_elements = [
            make(
                "queue",
                "preview-queue",
                max_size_buffers=2,
                max_size_bytes=0,
                max_size_time=0,
                leaky=2,
            ),
            make("videoconvert", "preview-convert"),
            self._create_preview_sink(),
        ]
        add_all(self.pipeline, preview_elements)
        self._link([output_tee, *preview_elements])

        # --- видеоветвь записи -------------------------------------------
        queue = make(
            "queue",
            "record-queue",
            max_size_buffers=4,
            max_size_bytes=0,
            max_size_time=0,
            leaky=0,
        )
        convert = make("videoconvert", "record-convert")
        encoder = make(self.options.encoder.factory, "record-encoder")
        self.bitrate = set_encoder_bitrate(encoder, self.bitrate)
        parser = make(self.options.encoder.parser, "record-parser")
        container = container_spec(self.options.container)
        mux = make(container.muxer, "record-mux")
        self.mux_name = container.muxer
        filesink = make("filesink", "record-file")
        filesink.set_property("location", str(self.part_path))
        filesink.set_property("sync", False)
        filesink.set_property("async", False)
        record_elements = [queue, convert, encoder, parser, mux, filesink]
        add_all(self.pipeline, record_elements)
        self._link([output_tee, queue, convert, encoder, parser])

        video_pad = None
        try:
            video_pad = mux.request_pad_simple("video_%u")
        except Exception:  # noqa: BLE001
            video_pad = None
        if video_pad is not None:
            if parser.get_static_pad("src").link(video_pad) != Gst.PadLinkReturn.OK:
                raise RecordingPipelineError(_('не удалось подключить видео к {}').format(self.mux_name))
        elif not parser.link(mux):
            raise RecordingPipelineError(_('не удалось подключить видео к {}').format(self.mux_name))
        if not mux.link(filesink):
            raise RecordingPipelineError(_('не удалось подключить файл записи'))
        self.mux = mux
        self.filesink = filesink

        # --- звук ---------------------------------------------------------
        if self.options.audio_device is not None:
            try:
                self.audio = build_audio_branch(
                    self.pipeline,
                    self.options.audio_device,
                    self.options.audio_gain,
                    mux,
                    codec=self.options.audio_codec,
                    bitrate_kbps=self.options.audio_bitrate_kbps,
                )
                self.audio_active = True
            except Exception as error:  # noqa: BLE001 - видео важнее
                log.warning("аудиоветка не создана, запись без звука: %s", error)
                self.audio = None
                self.audio_active = False
                self.audio_error = str(error)

        self._setup_bus()

    def _close_screen_captures(self) -> None:
        if self.dual is not None and getattr(self.dual, "front_screen_capture", None) is not None:
            self.dual.front_screen_capture.close()
            self.dual.front_screen_capture = None
        if self.screen_capture is not None:
            self.screen_capture.close()
            self.screen_capture = None

    def _link(self, elements: list[Gst.Element]) -> None:
        for left, right in zip(elements, elements[1:]):
            if not left.link(right):
                raise RecordingPipelineError(
                    _('не удалось связать {} → {}').format(left.get_name(), right.get_name())
                )

    def _create_preview_sink(self) -> Gst.Element:
        requested = os.environ.get("CAMERA_RECORDER_PREVIEW_SINK", "paintable")
        sink = None
        if requested != "appsink":
            sink = Gst.ElementFactory.make("gtk4paintablesink", "preview-sink")
        if sink is not None:
            sink.set_property("async", False)
            sink.set_property("sync", False)
            self._paintable = sink.get_property("paintable")
            self.preview_sink = sink
            return sink
        log.warning("gtk4paintablesink недоступен, запись с резервным appsink")
        sink = make(
            "appsink",
            "preview-sink",
            emit_signals=True,
            max_buffers=2,
            drop=True,
            sync=False,
            caps=caps("video/x-raw,format=RGBA"),
        )
        sink.set_property("async", False)
        sink.connect("new-sample", self._on_new_sample)
        return sink

    def _setup_bus(self) -> None:
        # Синхронный обработчик работает и без GLib MainLoop (важно для
        # остановки из фонового потока) и не конкурирует с timed_pop_filtered.
        self._bus = self.pipeline.get_bus()
        self._bus.set_sync_handler(self._on_bus_message)

    def _on_bus_message(self, _bus, message):
        if message.type == Gst.MessageType.EOS:
            self._eos_event.set()
        elif message.type == Gst.MessageType.ERROR:
            error, debug = message.parse_error()
            with self._bus_lock:
                self._bus_error = error.message
            self._eos_event.set()
            log.error("ошибка записи: %s (%s)", error.message, debug)
            if not self._stopping and self.on_error is not None:
                GLib.idle_add(self.on_error, _('Ошибка записи: {}').format(error.message))
        elif message.type == Gst.MessageType.ELEMENT:
            structure = message.get_structure()
            if structure is not None and structure.get_name() == "level" and self.level_callback is not None:
                try:
                    peak = structure.get_value("peak")
                    if not isinstance(peak, (list, tuple)):
                        peak = [peak]
                    peaks = [float(value) for value in peak]
                    GLib.idle_add(self.level_callback, peaks)
                except Exception as error:  # noqa: BLE001
                    log.debug("level: %s", error)
        return Gst.BusSyncReply.PASS

    # ------------------------------------------------------------------ state
    def start(self) -> None:
        self._eos_event.clear()
        with self._bus_lock:
            self._bus_error = None
        if self.worker is not None:
            self.worker.start()
        if self.front_worker is not None:
            self.front_worker.start()
        result = self.pipeline.set_state(Gst.State.PLAYING)
        if result == Gst.StateChangeReturn.FAILURE:
            self.abort()
            raise RecordingPipelineError(_('не удалось запустить запись: pipeline не перешёл в PLAYING'))
        if result == Gst.StateChangeReturn.ASYNC:
            # Дожидаемся PLAYING до отправки EOS, иначе очень короткая запись
            # может потерять EOS во время preroll.
            state_result, current, _pending = self.pipeline.get_state(5 * Gst.SECOND)
            if state_result == Gst.StateChangeReturn.FAILURE or current != Gst.State.PLAYING:
                with self._bus_lock:
                    error_message = self._bus_error
                self.abort()
                raise RecordingPipelineError(
                    error_message
                    or _('не удалось перейти в PLAYING (состояние {})').format(current.value_nick)
                )
        elif result != Gst.StateChangeReturn.SUCCESS:
            with self._bus_lock:
                error_message = self._bus_error
            self.abort()
            raise RecordingPipelineError(error_message or _('pipeline не запустился'))
        with self._bus_lock:
            error_message = self._bus_error
        if error_message:
            self.abort()
            raise RecordingPipelineError(error_message)
        if not self.test_pattern and not self._is_screen and self.capture_caps is not None:
            deadline = time.monotonic() + 1.0
            while time.monotonic() < deadline and self.actual_mode is None:
                pad = self.capture_caps.get_static_pad("src")
                current_caps = pad.get_current_caps() if pad else None
                self.actual_mode = parse_negotiated_caps(current_caps)
                if current_caps is not None and self.actual_mode is not None:
                    self.negotiated_caps_text = current_caps.to_string()
                if self.actual_mode is None:
                    time.sleep(0.02)
            if not actual_matches_plan(self.actual_mode, self.mode):
                self.abort()
                actual = self.actual_mode
                raise RecordingPipelineError(
                    _('камера не применила выбранный режим {}; фактически ').format(self.mode.label)
                    + (
                        f"{actual.width}×{actual.height}@{actual.fps:g} {actual.format}"
                        if actual else _('не подтверждён')
                    )
                )
        self._started = time.monotonic()
        log.info(
            "запись: %s, %s, %s, %d Кбит/с, звук=%s%s%s",
            self.final_path,
            self.options.encoder.factory,
            self.mode.label,
            self.bitrate,
            "да" if self.audio_active else "нет",
            ", размытие" if self.worker else "",
            ", экран" if self._is_screen else "",
            (
                f", вторая камера: {self.options.front_camera.name} ({self.options.front_mask})"
                if self.options.front_camera is not None
                else ""
            ),
        )

    def stop(self, timeout: float = FINALIZE_TIMEOUT) -> Path:
        if self._stopping:
            return self.final_path
        self._stopping = True
        self._eos_event.clear()
        with self._bus_lock:
            error_before_eos = self._bus_error
        completed = False
        if error_before_eos is None:
            self.pipeline.send_event(Gst.Event.new_eos())
            completed = self._eos_event.wait(timeout)
        with self._bus_lock:
            error_message = self._bus_error or error_before_eos
        self.pipeline.set_state(Gst.State.NULL)
        if self.worker is not None:
            self.worker.stop()
        if self.front_worker is not None:
            self.front_worker.stop()
        self._close_screen_captures()
        if not completed and error_message is None:
            error_message = _('запись не завершилась за отведённое время')
        if not self.part_path.exists():
            raise RecordingPipelineError(error_message or _('файл записи не создан'))
        size = self.part_path.stat().st_size
        if size == 0:
            self.part_path.unlink(missing_ok=True)
            raise RecordingPipelineError(error_message or _('файл записи пуст'))
        if error_message:
            raise RecordingPipelineError(
                _('{}; незавершённый файл оставлен: {}').format(error_message, self.part_path)
            )
        self.part_path.replace(self.final_path)
        log.info("запись завершена: %s (%d байт)", self.final_path, size)
        return self.final_path

    def abort(self) -> None:
        self._stopping = True
        self.pipeline.set_state(Gst.State.NULL)
        if self.worker is not None:
            self.worker.stop()
        if self.front_worker is not None:
            self.front_worker.stop()
        self._close_screen_captures()
        self.part_path.unlink(missing_ok=True)

    @property
    def elapsed(self) -> float:
        return max(0.0, time.monotonic() - self._started) if self._started else 0.0

    @property
    def output_path(self) -> Path:
        return self.final_path

    def paintable(self):
        if self.preview_sink is not None:
            try:
                return self.preview_sink.get_property("paintable")
            except Exception:  # noqa: BLE001
                pass
        return self._texture or self._paintable

    def _on_new_sample(self, sink) -> Gst.FlowReturn:
        try:
            sample = sink.pull_sample()
            if sample is None:
                return Gst.FlowReturn.OK
            buffer = sample.get_buffer()
            sample_caps = sample.get_caps()
            structure = sample_caps.get_structure(0)
            width = int(structure.get_value("width"))
            height = int(structure.get_value("height"))
            success, info = buffer.map(Gst.MapFlags.READ)
            if not success:
                return Gst.FlowReturn.OK
            try:
                data = bytes(info.data)
            finally:
                buffer.unmap(info)
            if Gdk is None:
                return Gst.FlowReturn.OK
            self._texture = Gdk.MemoryTexture.new(
                width, height, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(data), width * 4
            )
        except Exception as error:  # noqa: BLE001
            log.debug("appsink записи: %s", error)
        return Gst.FlowReturn.OK
