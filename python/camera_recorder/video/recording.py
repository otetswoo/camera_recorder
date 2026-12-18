"""Ветвь записи в работающем pipeline предпросмотра."""

from __future__ import annotations
from ..i18n import _

import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from ..audio.devices import AudioDevice
from ..audio.recording import AudioBranch, build_audio_branch
from ..utils.paths import (
    free_space_bytes,
    human_bytes,
    part_path_for,
    recording_file_name,
    unique_path,
)
from .encoders import EncoderInfo, clamp_bitrate
from .pipeline import PipelineError, ensure_gst
from .preview import PreviewPipeline

log = logging.getLogger(__name__)

MIN_FREE_SPACE = 200 * 1024 * 1024
FINALIZE_TIMEOUT = 15.0


class RecordingError(RuntimeError):
    pass


@dataclass
class RecordingOptions:
    encoder: EncoderInfo
    bitrate_kbps: int
    output_dir: Path
    audio_device: AudioDevice | None = None
    audio_gain: int = 100


class Recorder:
    """Добавляет ветвь записи к tee предпросмотра и финализирует MP4."""

    def __init__(self, preview: PreviewPipeline, options: RecordingOptions) -> None:
        ensure_gst()
        self.preview = preview
        self.options = options
        self.pipeline = preview.pipeline
        self.tee = preview.tee
        if self.tee is None:
            raise RecordingError(_('у предпросмотра нет tee'))
        self.bitrate = clamp_bitrate(options.encoder.factory, options.bitrate_kbps)
        self.output_dir = options.output_dir.expanduser()
        self.final_path = unique_path(self.output_dir, recording_file_name())
        self.part_path = part_path_for(self.final_path)
        self.elements: list[Gst.Element] = []
        self.tee_pad: Gst.Pad | None = None
        self.audio: AudioBranch | None = None
        self.audio_active = False
        self.started_at = 0.0
        self._eos = threading.Event()
        self._error: str | None = None
        self._removed = False

    # ------------------------------------------------------------------ start
    def start(self) -> None:
        self._prepare_output()
        self.pipeline = self.preview.pipeline
        queue = self._make("queue", "record-queue")
        convert = self._make("videoconvert", "record-convert")
        encoder = self._make(self.options.encoder.factory, "record-encoder")
        if encoder.find_property("bitrate") is not None:
            try:
                encoder.set_property("bitrate", self.bitrate)
            except (TypeError, ValueError) as error:
                raise RecordingError(_('не удалось задать битрейт: {}').format(error)) from error
        parser = self._make(self.options.encoder.parser, "record-parser")
        mux = self._make("mp4mux", "record-mux")
        filesink = self._make("filesink", "record-file")
        filesink.set_property("location", str(self.part_path))
        filesink.set_property("sync", False)
        filesink.set_property("async", False)

        queue.set_property("max-size-buffers", 4)
        queue.set_property("max-size-bytes", 0)
        queue.set_property("max-size-time", 0)
        queue.set_property("leaky", 0)

        elements = [queue, convert, encoder, parser, mux, filesink]
        for element in elements:
            if not self.pipeline.add(element):
                raise RecordingError(_('не удалось добавить {}').format(element.get_name()))
        self.elements.extend(elements)

        self.tee_pad = self.tee.request_pad_simple("src_%u")
        if self.tee_pad is None:
            self.abort()
            raise RecordingError(_('не удалось получить ветвь tee для записи'))
        if self.tee_pad.link(queue.get_static_pad("sink")) != Gst.PadLinkReturn.OK:
            self.abort()
            raise RecordingError(_('не удалось подключить очередь записи'))
        for left, right in ((queue, convert), (convert, encoder), (encoder, parser)):
            if not left.link(right):
                self.abort()
                raise RecordingError(_('не удалось связать {} → {}').format(left.get_name(), right.get_name()))

        video_pad = None
        try:
            video_pad = mux.request_pad_simple("video_%u")
        except Exception:  # noqa: BLE001
            video_pad = None
        if video_pad is not None:
            if parser.get_static_pad("src").link(video_pad) != Gst.PadLinkReturn.OK:
                self.abort()
                raise RecordingError(_('не удалось подключить видео к mp4mux'))
        elif not parser.link(mux):
            self.abort()
            raise RecordingError(_('не удалось подключить видео к mp4mux'))
        if not mux.link(filesink):
            self.abort()
            raise RecordingError(_('не удалось подключить файл записи'))

        probe_pad = filesink.get_static_pad("sink")
        if probe_pad is not None:
            probe_pad.add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, self._on_event)

        # Сначала запускаем видеоветвь, затем подключаем звук: mp4mux
        # должен получить caps видео до того, как аудиобуферы заполнят очередь.
        for element in elements:
            element.sync_state_with_parent()

        if self.options.audio_device is not None:
            try:
                self.audio = build_audio_branch(
                    self.pipeline,
                    self.options.audio_device,
                    self.options.audio_gain,
                    mux,
                )
                self.elements.extend(self.audio.elements)
                self.audio_active = True
                self.preview.level_callback = self._on_level
            except Exception as error:  # noqa: BLE001 - запись без звука важнее
                log.warning("аудиоветка не создана, запись без звука: %s", error)
                self.audio = None
                self.audio_active = False
                self.preview.level_callback = None

        self.started_at = time.monotonic()
        log.info(
            "запись: %s, %s, %d Кбит/с, %s, звук=%s",
            self.final_path,
            self.options.encoder.factory,
            self.bitrate,
            self.options.encoder.codec,
            "да" if self.audio_active else "нет",
        )

    def _prepare_output(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        free = free_space_bytes(self.output_dir)
        if free is not None and free < MIN_FREE_SPACE:
            raise RecordingError(
                _('Недостаточно свободного места в {}: доступно {}').format(self.output_dir, human_bytes(free))
            )
        self.final_path = unique_path(self.output_dir, recording_file_name())
        self.part_path = part_path_for(self.final_path)

    def _make(self, factory: str, name: str) -> Gst.Element:
        element = Gst.ElementFactory.make(factory, name)
        if element is None:
            raise RecordingError(_('не найден элемент GStreamer «{}»').format(factory))
        return element

    # ------------------------------------------------------------------ events
    def _on_event(self, _pad, info) -> Gst.PadProbeReturn:
        event = info.get_event()
        if event is not None and event.type == Gst.EventType.EOS:
            self._eos.set()
        return Gst.PadProbeReturn.OK

    def _on_level(self, peak_db: list[float]) -> None:
        handler = getattr(self, "level_handler", None)
        if handler is not None:
            handler(peak_db)

    # ------------------------------------------------------------------- stop
    def stop(self, timeout: float = FINALIZE_TIMEOUT) -> Path:
        if self._removed:
            return self.final_path
        self._send_eos()
        completed = self._eos.wait(timeout)
        if not completed:
            log.error("финализация MP4 не завершилась за %.1f с", timeout)
            self._error = _('запись не завершилась за отведённое время')
        self._remove_branch()
        if not self.part_path.exists():
            raise RecordingError(self._error or _('файл записи не создан'))
        size = self.part_path.stat().st_size
        if size == 0:
            try:
                self.part_path.unlink()
            except OSError:
                pass
            raise RecordingError(self._error or _('файл записи пуст: видео не записано'))
        if self._error and not completed:
            # Даже при тайм-ауте сохраняем читаемый файл, если mux успел закрыть контейнер.
            log.warning("сохраняю файл после тайм-аута финализации: %s (%d байт)", self.part_path, size)
        try:
            self.part_path.replace(self.final_path)
        except OSError as error:
            raise RecordingError(_('не удалось переименовать {}: {}').format(self.part_path, error)) from error
        log.info("запись завершена: %s (%d байт)", self.final_path, size)
        if self._error:
            raise RecordingError(self._error)
        return self.final_path

    def _send_eos(self) -> None:
        event = Gst.Event.new_eos()
        if self.tee_pad is not None:
            # EOS — downstream-событие; push_event отправляет его от src-площадки
            # tee в ветвь записи, не затрагивая ветвь предпросмотра.
            if hasattr(self.tee_pad, "push_event"):
                self.tee_pad.push_event(event)
            else:
                self.tee_pad.send_event(event)
        if self.audio is not None:
            # EOS отправляется перед очередью, чтобы буферы, уже стоящие
            # в queue, дошли до mp4mux в правильном порядке. Если отправить
            # EOS на src-площадку queue, mux финализирует пустую дорожку.
            parser_pad = self.audio.parser.get_static_pad("src")
            if parser_pad is not None:
                audio_event = Gst.Event.new_eos()
                if hasattr(parser_pad, "push_event"):
                    parser_pad.push_event(audio_event)
                else:
                    parser_pad.send_event(audio_event)

    def _remove_branch(self) -> None:
        if self._removed:
            return
        self._removed = True
        self.preview.level_callback = None
        for element in reversed(self.elements):
            try:
                self.pipeline.remove(element)
            except Exception as error:  # noqa: BLE001
                log.debug("не удалось убрать %s: %s", element.get_name(), error)
            try:
                element.set_state(Gst.State.NULL)
            except Exception:  # noqa: BLE001
                pass
        if self.tee_pad is not None:
            try:
                self.tee.release_request_pad(self.tee_pad)
            except Exception:  # noqa: BLE001
                pass
            self.tee_pad = None
        self.elements.clear()
        self.audio = None

    def abort(self, remove_file: bool = True) -> None:
        self._removed = True
        self.preview.level_callback = None
        for element in reversed(self.elements):
            try:
                self.pipeline.remove(element)
            except Exception:  # noqa: BLE001
                pass
            try:
                element.set_state(Gst.State.NULL)
            except Exception:  # noqa: BLE001
                pass
        if self.tee_pad is not None:
            try:
                self.tee.release_request_pad(self.tee_pad)
            except Exception:  # noqa: BLE001
                pass
            self.tee_pad = None
        self.elements.clear()
        self.audio = None
        if remove_file:
            try:
                self.part_path.unlink(missing_ok=True)
            except OSError:
                pass
        log.warning("запись прервана")

    @property
    def elapsed(self) -> float:
        return max(0.0, time.monotonic() - self.started_at) if self.started_at else 0.0

    @property
    def output_path(self) -> Path:
        return self.final_path

    @property
    def audio_error(self) -> str | None:
        return self._error
