from __future__ import annotations

import pytest

from camera_recorder import diagnostics


@pytest.mark.integration
def test_self_test_records_test_source(tmp_path):
    result = diagnostics.self_test(seconds=2, test_source=True, output_dir=tmp_path)
    assert result == 0
    files = list(tmp_path.glob("*.mp4"))
    assert files, "self-test не создал MP4"
    assert files[0].stat().st_size > 1024


@pytest.mark.integration
def test_recording_pipeline_stop_releases_resources(tmp_path):
    import time
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
    from camera_recorder.camera.device import CameraDevice
    from camera_recorder.video import encoders
    from camera_recorder.video.profiles import ModePlan
    from camera_recorder.video.session import RecordingPipeline, SessionOptions

    info = next(
        (
            item
            for item in encoders.detect()
            if item.factory in ("x264enc", "openh264enc", "vah264enc", "x265enc")
            and item.available
        ),
        None,
    )
    if info is None:
        pytest.skip("нет доступного видеокодировщика для тестовой записи")
    camera = CameraDevice(id="test", name="Test", path="/dev/null")
    plan = ModePlan(320, 180, 10, 10, False, "YUYV")
    options = SessionOptions(
        encoder=info,
        bitrate_kbps=300,
        output_dir=tmp_path,
        container="mp4",
        audio_codec="aac",
    )
    pipeline = RecordingPipeline(camera, plan, options, test_pattern=True)
    pipeline.start()
    time.sleep(0.5)
    path = pipeline.stop(timeout=8.0)
    assert path.exists() and path.stat().st_size > 0
    state = pipeline.pipeline.get_state(0)[1]
    assert state == Gst.State.NULL
    assert pipeline.worker is None


@pytest.mark.integration
def test_screen_capture_chain_delivers_frames_with_test_source():
    import gi

    gi.require_version("Gst", "1.0")
    gi.require_version("GstApp", "1.0")
    from gi.repository import GLib, Gst

    from camera_recorder.camera.screen import create_screen_capture
    from camera_recorder.video.pipeline import add_all, ensure_gst, link_many, make
    from camera_recorder.video.profiles import ModePlan

    ensure_gst()
    plan = ModePlan(320, 180, 10, 10, False, "YUYV")
    capture = create_screen_capture(plan, test_pattern=True)
    pipeline = Gst.Pipeline.new("screen-frame-test")
    convert = make("videoconvert", name="out-convert")
    sink = make(
        "appsink",
        name="out-sink",
        emit_signals=True,
        max_buffers=1,
        drop=True,
        sync=False,
        caps=Gst.Caps.from_string("video/x-raw,format=RGBA"),
    )
    elements = [*capture.elements, convert, sink]
    add_all(pipeline, elements)
    link_many(elements)
    result = {}

    def on_sample(appsink):
        sample = appsink.emit("pull-sample")
        if sample is not None:
            structure = sample.get_caps().get_structure(0)
            result["size"] = (
                structure.get_value("width"),
                structure.get_value("height"),
            )
            GLib.idle_add(loop.quit)
        return Gst.FlowReturn.OK

    sink.connect("new-sample", on_sample)
    pipeline.set_state(Gst.State.PLAYING)
    loop = GLib.MainLoop()
    GLib.timeout_add_seconds(6, lambda: (result.setdefault("timeout", True), loop.quit(), False)[-1])
    loop.run()
    pipeline.set_state(Gst.State.NULL)
    capture.close()
    assert result.get("size") == (320, 180)
