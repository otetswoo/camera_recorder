"""Предпросмотр камеры через GStreamer и GTK4."""

from __future__ import annotations
from ..i18n import _

import logging
import os
import time

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import GLib, Gst, GstApp  # noqa: E402

try:
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk  # noqa: E402
except (ImportError, ValueError):  # pragma: no cover - GTK обязателен для UI
    Gdk = None

from ..camera.device import CameraDevice
from ..camera.screen import create_screen_capture
from ..effects.background_blur import BackgroundBlurWorker, BlurSettings
from .dual import attach_dual_compositor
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


class PreviewPipeline:
    def __init__(
        self,
        camera: CameraDevice,
        mode: ModePlan,
        *,
        blur: BlurSettings | None = None,
        test_pattern: bool = False,
        on_error=None,
        on_frame=None,
        front_camera=None,
        front_mask: str = "none",
        front_mask_position: str | None = None,
        front_mask_size: int | None = None,
        front_blur: BlurSettings | None = None,
        front_width: int | None = None,
        front_height: int | None = None,
        front_fps: int | None = None,
        screen_restore_token: str | None = None,
        cancel_event=None,
    ) -> None:
        ensure_gst()
        self.camera = camera
        self.mode = mode
        self.blur = blur if blur and blur.enabled else None
        self.test_pattern = test_pattern
        self.on_error = on_error
        self.on_frame = on_frame
        self.front_camera = front_camera
        self.front_mask = front_mask
        self.front_mask_position = front_mask_position
        self.front_mask_size = front_mask_size
        self.front_width = front_width
        self.front_height = front_height
        self.front_fps = front_fps
        self.front_blur = front_blur if front_blur and front_blur.enabled else None
        self._is_screen = bool(getattr(camera, "is_screen", False)) and not test_pattern
        self.screen_restore_token = screen_restore_token
        self.cancel_event = cancel_event
        self.screen_capture = None
        self.dual = None
        self.front_worker: BackgroundBlurWorker | None = None
        self.level_callback = None
        self.worker: BackgroundBlurWorker | None = None
        self._stopping = False
        self._texture = None
        self._paintable = None
        self._bus = None
        self._bus_watch = False
        self.pipeline = Gst.Pipeline.new("camera-preview")
        self.preview_sink: Gst.Element
        self.sink_kind = "gtk4paintablesink"
        self.tee: Gst.Element | None = None
        self.appsink: Gst.Element | None = None
        self.appsrc: Gst.Element | None = None
        self.capture_caps: Gst.Element | None = None
        self.actual_mode: ActualMode | None = None
        self.negotiated_caps_text: str | None = None
        try:
            self._build()
        except Exception:
            if self.dual is not None and getattr(self.dual, "front_screen_capture", None) is not None:
                self.dual.front_screen_capture.close()
                self.dual.front_screen_capture = None
            if self.screen_capture is not None:
                self.screen_capture.close()
                self.screen_capture = None
            raise

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        elements: list[Gst.Element] = []
        if self._is_screen:
            self.screen_capture = create_screen_capture(
                self.mode,
                prefix="preview-screen-",
                name_prefix="camera",
                restore_token=self.screen_restore_token,
                cancel_event=self.cancel_event,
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
                elements.append(make("videorate", "frame-rate"))
                elements.append(
                    make(
                        "capsfilter",
                        "rate-caps",
                        caps=caps(f"video/x-raw,framerate={self.mode.target_fps}/1"),
                    )
                )

        if self.blur is not None:
            self.appsink = make(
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
            elements.append(self.appsink)
            add_all(self.pipeline, elements)
            self._link(elements)

            self.appsrc = make(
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
            # appsrc и его ветвь добавляются отдельно от цепочки захвата.
            tee_elements = [
                self.appsrc,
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
            ]
            self.tee = make("tee", "camera-tee")
            tee_elements.append(self.tee)
            add_all(self.pipeline, tee_elements)
            self._link(tee_elements)
            self.worker = BackgroundBlurWorker(
                self.appsink,
                self.appsrc,
                self.mode.width,
                self.mode.height,
                self.mode.target_fps,
                self.blur,
            )
        else:
            self.tee = make("tee", "camera-tee")
            elements.append(self.tee)
            add_all(self.pipeline, elements)
            self._link(elements)

        output_tee = self.tee
        if self.front_camera is not None:
            self.dual = attach_dual_compositor(
                self.pipeline,
                self.tee,
                self.mode.width,
                self.mode.height,
                self.mode.target_fps,
                self.front_camera,
                self.front_mask,
                test_pattern=self.test_pattern,
                prefix="preview-dual-",
                front_blur=self.front_blur,
                front_restore_token=self.screen_restore_token,
                front_mask_position=self.front_mask_position,
                front_mask_size=self.front_mask_size,
                front_width=self.front_width,
                front_height=self.front_height,
                front_fps=self.front_fps,
                compact_front=self._is_screen,
                cancel_event=self.cancel_event,
            )
            self.front_worker = self.dual.front_worker
            output_tee = self.dual.output_tee

        preview_queue = make(
            "queue",
            "preview-queue",
            max_size_buffers=2,
            max_size_bytes=0,
            max_size_time=0,
            leaky=2,
        )
        preview_convert = make("videoconvert", "preview-convert")
        preview_sink = self._create_preview_sink()
        self.preview_sink = preview_sink
        preview_elements = [preview_queue, preview_convert, preview_sink]
        add_all(self.pipeline, preview_elements)
        self._link(preview_elements)
        self._link([output_tee, preview_queue])

        self._setup_bus()

    def _link(self, elements: list[Gst.Element]) -> None:
        for left, right in zip(elements, elements[1:]):
            if not left.link(right):
                raise PipelineError(
                    _('не удалось связать {} → {} ({})').format(left.get_name(), right.get_name(), self.mode.label)
                )

    def _create_preview_sink(self) -> Gst.Element:
        requested = os.environ.get("CAMERA_RECORDER_PREVIEW_SINK", "paintable")
        sink = None
        if requested != "appsink":
            sink = Gst.ElementFactory.make("gtk4paintablesink", "preview-sink")
        if sink is not None:
            try:
                # appsrc в blur-ветви не отдаёт кадр до первого push;
                # асинхронный preroll здесь приводит к взаимоблокировке.
                sink.set_property("async", False)
                sink.set_property("sync", False)
                self._paintable = sink.get_property("paintable")
                self.sink_kind = "gtk4paintablesink"
                return sink
            except Exception as error:  # noqa: BLE001
                log.warning("gtk4paintablesink не отдал paintable: %s", error)
        log.warning(
            "gtk4paintablesink недоступен, используется appsink RGBA (дороже по CPU)"
        )
        self.sink_kind = "appsink"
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
        self._bus = self.pipeline.get_bus()
        self._bus.add_signal_watch()
        self._bus_watch = True
        self._bus.connect("message::error", self._on_error_message)
        self._bus.connect("message::eos", self._on_eos_message)
        self._bus.connect("message::element", self._on_element_message)

    # ------------------------------------------------------------------ state
    def start(self) -> None:
        if self.cancel_event is not None and self.cancel_event.is_set():
            self.stop()
            raise PipelineError(_('не удалось запустить камеру'))
        if self.worker is not None:
            self.worker.start()
        if self.front_worker is not None:
            self.front_worker.start()
        result = self.pipeline.set_state(Gst.State.PLAYING)
        if result == Gst.StateChangeReturn.FAILURE:
            self.stop()
            raise PipelineError(_('не удалось запустить камеру'))
        if result == Gst.StateChangeReturn.ASYNC:
            state_result, state, _pending = self.pipeline.get_state(5 * Gst.SECOND)
            if state_result == Gst.StateChangeReturn.FAILURE or state != Gst.State.PLAYING:
                self.stop()
                raise PipelineError(_('камера не перешла в состояние PLAYING'))
        if self.cancel_event is not None and self.cancel_event.is_set():
            self.stop()
            raise PipelineError(_('не удалось запустить камеру'))
        if self._is_screen:
            self.actual_mode = self._read_negotiated_mode()
        else:
            self.actual_mode = self._read_negotiated_mode()
        if not self.test_pattern and not self._is_screen:
            if self.actual_mode is None:
                self.stop()
                raise PipelineError(_('не удалось подтвердить параметры видеопотока (negotiated caps)'))
            if not actual_matches_plan(self.actual_mode, self.mode):
                actual = self.actual_mode
                self.stop()
                raise PipelineError(
                    _('камера не применила выбранный режим {}; фактически {}×{}@{:g} {}').format(self.mode.label, actual.width, actual.height, actual.fps, actual.format)
                )
        log.info(
            "предпросмотр: %s, %s, подтверждено: %s, sink=%s%s%s%s",
            self.camera.name,
            self.mode.label,
            self.actual_mode,
            self.sink_kind,
            ", размытие" if self.worker else "",
            ", экран" if self._is_screen else "",
            (
                f", вторая камера: {self.front_camera.name} ({self.front_mask})"
                if getattr(self, "front_camera", None) is not None
                else ""
            ),
        )

    def _read_negotiated_mode(self) -> ActualMode | None:
        pads = []
        if self.capture_caps is not None:
            pads.append(self.capture_caps.get_static_pad("src"))
        source = self.pipeline.get_by_name("camera-source")
        if source is not None:
            pads.append(source.get_static_pad("src"))
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            for pad in pads:
                if pad is None:
                    continue
                current = pad.get_current_caps()
                actual = parse_negotiated_caps(current)
                if actual is not None:
                    if current is not None:
                        self.negotiated_caps_text = current.to_string()
                    return actual
            time.sleep(0.02)
        return None

    def stop(self) -> None:
        self._stopping = True
        self.pipeline.set_state(Gst.State.NULL)
        self._wait_for_null(1.0)
        if self.worker is not None:
            self.worker.stop()
        if self.front_worker is not None:
            self.front_worker.stop()
        if self.dual is not None and getattr(self.dual, "front_screen_capture", None) is not None:
            self.dual.front_screen_capture.close()
            self.dual.front_screen_capture = None
        if self.screen_capture is not None:
            self.screen_capture.close()
            self.screen_capture = None
        if self._bus is not None and self._bus_watch:
            self._bus.remove_signal_watch()
            self._bus_watch = False
        log.info("предпросмотр остановлен")

    def _wait_for_null(self, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            _result, state, _pending = self.pipeline.get_state(0)
            if state == Gst.State.NULL:
                return
            time.sleep(0.02)
        log.warning("pipeline не перешёл в NULL за %.1f с", timeout)

    def paintable(self):
        # У gtk4paintablesink запрашиваем paintable после запуска pipeline:
        # объект, полученный до PLAYING, может остаться пустым.
        if self.sink_kind == "gtk4paintablesink" and self.preview_sink is not None:
            try:
                return self.preview_sink.get_property("paintable")
            except Exception:  # noqa: BLE001
                pass
        return self._texture or self._paintable

    def elapsed_state(self) -> str:
        _result, state, _pending = self.pipeline.get_state(0)
        return state.value_nick

    # ------------------------------------------------------------------ events
    def _on_error_message(self, _bus, message) -> None:
        error, debug = message.parse_error()
        text = error.message
        log.error("ошибка GStreamer: %s (%s)", text, debug)
        if not self._stopping and self.on_error:
            GLib.idle_add(self.on_error, _('Ошибка видео: {}').format(text))

    def _on_eos_message(self, _bus, _message) -> None:
        if not self._stopping:
            log.warning("поток GStreamer неожиданно завершился (EOS)")
            if self.on_error:
                GLib.idle_add(self.on_error, _('Видеопоток завершился'))

    def _on_element_message(self, _bus, message) -> None:
        structure = message.get_structure()
        if structure is None or structure.get_name() != "level":
            return
        callback = self.level_callback
        if callback is None:
            return
        try:
            peak = structure.get_value("peak")
            if not isinstance(peak, (list, tuple)):
                peak = [peak]
            callback([float(value) for value in peak])
        except Exception as error:  # noqa: BLE001
            log.debug("не удалось прочитать уровень звука: %s", error)

    def _on_new_sample(self, sink: GstApp.AppSink) -> Gst.FlowReturn:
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
            texture = Gdk.MemoryTexture.new(
                width,
                height,
                Gdk.MemoryFormat.R8G8B8A8,
                GLib.Bytes.new(data),
                width * 4,
            )
            self._texture = texture
            if self.on_frame is not None:
                GLib.idle_add(self.on_frame, texture)
        except Exception as error:  # noqa: BLE001
            log.debug("appsink предпросмотра: %s", error)
        return Gst.FlowReturn.OK
