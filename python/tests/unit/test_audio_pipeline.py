from __future__ import annotations

import math
import time

import pytest

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from camera_recorder.audio.devices import AudioDevice
from camera_recorder.audio.recording import (
    AUDIO_QUEUE_TIME_NS,
    LEVEL_INTERVAL_NS,
    build_audio_branch,
)


@pytest.fixture(scope="module", autouse=True)
def _gst_initialized():
    if not Gst.is_initialized():
        Gst.init(None)


def _make_pipeline_with_mux():
    pipeline = Gst.Pipeline.new("audio-pipeline-test")
    mux = Gst.ElementFactory.make("mp4mux", "mux")
    sink = Gst.ElementFactory.make("fakesink", "sink")
    assert mux is not None and sink is not None
    assert pipeline.add(mux) and pipeline.add(sink)
    assert mux.link(sink)
    return pipeline, mux


def _pulse_device() -> AudioDevice:
    return AudioDevice("pulse:test", "mic", "test-source", api="pulse")


def test_build_audio_branch_configures_queue_level_and_chain():
    pipeline, mux = _make_pipeline_with_mux()
    try:
        branch = build_audio_branch(pipeline, _pulse_device(), 120, mux)
        assert [element.get_name() for element in branch.elements] == [
            "audio-source",
            "audio-convert",
            "audio-resample",
            "audio-caps",
            "audio-volume",
            "audio-level",
            "audio-encoder",
            "audio-parser",
            "audio-queue",
        ]
        # Очередь ограничена временем, а не четырьмя сжатыми кадрами (~85 мс):
        # иначе блокировка mux останавливает источник и теряет звук.
        assert branch.queue.get_property("max-size-buffers") == 0
        assert branch.queue.get_property("max-size-bytes") == 0
        assert branch.queue.get_property("max-size-time") == AUDIO_QUEUE_TIME_NS
        assert AUDIO_QUEUE_TIME_NS >= 3 * Gst.SECOND
        assert int(branch.queue.get_property("leaky")) == 0
        assert branch.level.get_property("interval") == LEVEL_INTERVAL_NS == 100_000_000
        assert branch.level.get_property("post-messages") is True
        assert branch.elements[3].get_property("caps").to_string() == (
            "audio/x-raw, rate=(int)48000, channels=(int)2"
        )
        assert branch.elements[4].get_property("volume") == pytest.approx(1.2)
        assert branch.elements[6].get_property("bitrate") == 128000
        for left, right in zip(branch.elements, branch.elements[1:]):
            assert left.get_static_pad("src").is_linked()
        assert branch.queue.get_static_pad("src").is_linked()
        assert branch.parser is branch.elements[7]
        assert branch.level is branch.elements[5]
    finally:
        pipeline.set_state(Gst.State.NULL)


def test_build_audio_branch_clamps_gain_and_supports_alsa():
    pipeline, mux = _make_pipeline_with_mux()
    try:
        branch = build_audio_branch(
            pipeline,
            AudioDevice("alsa:hw:0,0", "mic", "plughw:0,0", api="alsa"),
            -50,
            mux,
        )
        assert branch.elements[0].get_factory().get_name() == "alsasrc"
        assert branch.elements[0].get_property("device") == "plughw:0,0"
        assert branch.elements[4].get_property("volume") == 0.0
    finally:
        pipeline.set_state(Gst.State.NULL)


def test_build_audio_branch_rejects_unknown_api_without_leftovers():
    pipeline, mux = _make_pipeline_with_mux()
    before = pipeline.numchildren
    try:
        with pytest.raises(RuntimeError, match="неподдерживаемый API"):
            build_audio_branch(
                pipeline,
                AudioDevice("bad:1", "mic", "1", api="unknown"),
                100,
                mux,
            )
        assert pipeline.numchildren == before
    finally:
        pipeline.set_state(Gst.State.NULL)


def test_build_audio_branch_cleans_up_elements_on_link_failure():
    pipeline = Gst.Pipeline.new("audio-pipeline-failure")
    fake_mux = Gst.ElementFactory.make("fakesrc", "not-a-mux")
    assert fake_mux is not None
    assert pipeline.add(fake_mux)
    before = pipeline.numchildren
    try:
        with pytest.raises(RuntimeError, match="не удалось связать|не удалось подключить"):
            build_audio_branch(pipeline, _pulse_device(), 100, fake_mux)
        assert pipeline.numchildren == before
    finally:
        pipeline.set_state(Gst.State.NULL)


def _collect_level_messages(wave: str, volume: float) -> list[tuple[list[float], list[float]]]:
    pipeline = Gst.Pipeline.new(f"level-{wave}")
    source = Gst.ElementFactory.make("audiotestsrc", "src")
    level = Gst.ElementFactory.make("level", "level")
    sink = Gst.ElementFactory.make("fakesink", "sink")
    assert source is not None and level is not None and sink is not None
    source.set_property("wave", wave)
    source.set_property("volume", volume)
    source.set_property("num-buffers", 8)
    source.set_property("samplesperbuffer", 4800)
    level.set_property("interval", LEVEL_INTERVAL_NS)
    level.set_property("post-messages", True)
    sink.set_property("sync", False)
    for element in (source, level, sink):
        assert pipeline.add(element)
    assert source.link(level) and level.link(sink)
    bus = pipeline.get_bus()
    messages: list[tuple[list[float], list[float]]] = []
    try:
        pipeline.set_state(Gst.State.PLAYING)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            message = bus.timed_pop_filtered(
                Gst.SECOND, Gst.MessageType.ELEMENT | Gst.MessageType.EOS | Gst.MessageType.ERROR
            )
            if message is None:
                continue
            if message.type == Gst.MessageType.ERROR:
                error, debug = message.parse_error()
                raise AssertionError(f"{error.message}: {debug}")
            if message.type == Gst.MessageType.EOS:
                break
            structure = message.get_structure()
            if structure is not None and structure.get_name() == "level":
                peak = structure.get_value("peak")
                rms = structure.get_value("rms")
                messages.append((list(peak), list(rms)))
    finally:
        pipeline.set_state(Gst.State.NULL)
    return messages


def test_level_reports_real_peak_and_rms_for_half_scale_sine():
    messages = _collect_level_messages("sine", 0.5)
    steady = [
        (peak, rms)
        for peak, rms in messages
        if all(math.isfinite(value) and value > -60 for value in peak)
    ]
    assert steady, "level не прислал сообщений с ненулевым сигналом"
    peak, rms = steady[-1]
    assert peak[0] == pytest.approx(-6.0206, abs=0.05)
    assert rms[0] == pytest.approx(-9.0309, abs=0.05)


def test_level_posts_messages_during_silence():
    messages = _collect_level_messages("silence", 1.0)
    assert messages, "level не присылает сообщений при тишине"
    peak, rms = messages[0]
    assert all(value <= -60 for value in peak)
    assert all(value <= -60 or math.isnan(value) for value in rms)
