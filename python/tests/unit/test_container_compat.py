from __future__ import annotations

import pytest

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

from camera_recorder.video import compatibility, encoders
from camera_recorder.video.pipeline import PipelineError, ensure_gst


def _caps(text: str | None) -> Gst.Caps | None:
    if text is None:
        return None
    ensure_gst()
    result = Gst.Caps.from_string(text)
    assert result is not None
    return result


H264_SRC = (
    "video/x-h264,stream-format=(string){ avc, byte-stream },"
    "alignment=(string)au"
)
H265_SRC = (
    "video/x-h265,stream-format=(string)byte-stream,alignment=(string)au"
)
VP9_SRC = "video/x-vp9,profile=(string){ 0, 1, 2, 3 }"
AV1_SRC = (
    "video/x-av1,stream-format=(string)obu-stream,alignment=(string)tu"
)

MUX_VIDEO = {
    "mp4mux": (
        "video/x-h264,stream-format=(string){ avc, avc3 },alignment=(string)au; "
        "video/x-h265,stream-format=(string){ hvc1, hev1 },alignment=(string)au; "
        "video/x-vp9,profile=(string){ 0, 1, 2, 3 }; "
        "video/x-av1,stream-format=(string)obu-stream,alignment=(string)tu"
    ),
    "matroskamux": (
        "video/x-h264,stream-format=(string){ avc, avc3 },alignment=(string)au; "
        "video/x-h265,stream-format=(string){ hvc1, hev1 },alignment=(string)au; "
        "video/x-vp9; "
        "video/x-av1,stream-format=(string)obu-stream,alignment=(string)tu"
    ),
    "webmmux": (
        "video/x-vp9,width=(int)[ 16, 2147483647 ],height=(int)[ 16, 2147483647 ]; "
        "video/x-av1,stream-format=(string)obu-stream,alignment=(string)tu"
    ),
}
MUX_AUDIO = {
    "mp4mux": (
        "audio/mpeg,mpegversion=(int)4,stream-format=(string)raw,"
        "channels=(int)[ 1, 8 ],rate=(int)[ 1, 2147483647 ]; "
        "audio/x-opus,channels=(int)[ 1, 8 ],rate=(int)[ 1, 2147483647 ]"
    ),
    "matroskamux": (
        "audio/mpeg,mpegversion=(int){ 2, 4 },stream-format=(string)raw; "
        "audio/x-opus,channels=(int)[ 1, 8 ],rate=(int){ 48000 }"
    ),
    "webmmux": "audio/x-opus,channels=(int)[ 1, 2147483647 ]",
}


def base_factories() -> dict[str, dict[str, str]]:
    factories: dict[str, dict[str, str]] = {}
    for muxer in ("mp4mux", "matroskamux", "webmmux"):
        factories[muxer] = {
            "video": MUX_VIDEO[muxer],
            "audio": MUX_AUDIO[muxer],
        }
    factories.update(
        {
            "x264enc": {"src": H264_SRC, "sink": "video/x-raw"},
            "x265enc": {"src": H265_SRC, "sink": "video/x-raw"},
            "vp9enc": {"src": VP9_SRC, "sink": "video/x-raw"},
            "aomenc": {"src": AV1_SRC, "sink": "video/x-raw"},
            "h264parse": {
                "sink": "video/x-h264",
                "src": (
                    "video/x-h264,parsed=(boolean)true,"
                    "stream-format=(string){ avc, avc3, byte-stream },"
                    "alignment=(string){ au, nal }"
                ),
            },
            "h265parse": {
                "sink": "video/x-h265",
                "src": (
                    "video/x-h265,parsed=(boolean)true,"
                    "stream-format=(string){ hvc1, hev1, byte-stream },"
                    "alignment=(string){ au, nal }"
                ),
            },
            "vp9parse": {
                "sink": "video/x-vp9",
                "src": (
                    "video/x-vp9,parsed=(boolean)true,"
                    "alignment=(string){ super-frame, frame }"
                ),
            },
            "av1parse": {
                "sink": "video/x-av1",
                "src": (
                    "video/x-av1,parsed=(boolean)true,"
                    "stream-format=(string){ obu-stream, annexb },"
                    "alignment=(string){ obu, tu, frame }"
                ),
            },
            "avenc_aac": {
                "sink": "audio/x-raw",
                "src": (
                    "audio/mpeg,mpegversion=(int)4,channels=(int)[ 1, 16 ],"
                    "rate=(int)[ 4000, 96000 ],base-profile=(string)lc"
                ),
            },
            "aacparse": {
                "sink": "audio/mpeg,mpegversion=(int){ 2, 4 }",
                "src": (
                    "audio/mpeg,framed=(boolean)true,"
                    "mpegversion=(int){ 2, 4 },"
                    "stream-format=(string){ raw, adts, adif, loas }"
                ),
            },
            "opusenc": {"sink": "audio/x-raw", "src": "audio/x-opus"},
            "avenc_opus": {"sink": "audio/x-raw", "src": "unknown/unknown"},
            "opusparse": {
                "sink": "audio/x-opus",
                "src": "audio/x-opus,framed=(boolean)true",
            },
        }
    )
    return factories


class FakeInventory:
    def __init__(self, factories: dict[str, dict[str, str]]) -> None:
        self.factories = {
            name: dict(spec) for name, spec in factories.items()
        }

    def has_factory(self, name: str) -> bool:
        return name in self.factories

    def factory_names(self) -> set[str]:
        return set(self.factories)

    def src_caps(self, name: str):
        return _caps(self.factories.get(name, {}).get("src"))

    def sink_caps(self, name: str):
        return _caps(self.factories.get(name, {}).get("sink"))

    def mux_sink_caps(self, name: str, kind: str):
        return _caps(self.factories.get(name, {}).get(kind))


@pytest.fixture
def inventory(monkeypatch):
    fake = FakeInventory(base_factories())
    monkeypatch.setattr(compatibility, "_INVENTORY_FACTORY", lambda: fake)
    compatibility.clear_cache()
    yield fake
    compatibility.clear_cache()


def _install(monkeypatch, fake: FakeInventory) -> None:
    monkeypatch.setattr(compatibility, "_INVENTORY_FACTORY", lambda: fake)
    compatibility.clear_cache()


def test_matrix_from_fake_registry(inventory):
    assert compatibility.available_video_codecs("mp4") == ("h264", "hevc")
    assert compatibility.available_video_codecs("mkv") == (
        "h264",
        "hevc",
        "vp9",
        "av1",
    )
    assert compatibility.available_video_codecs("webm") == ("vp9", "av1")

    assert compatibility.available_audio_codecs("mp4") == ("aac",)
    assert compatibility.available_audio_codecs("mkv") == ("aac", "opus")
    assert compatibility.available_audio_codecs("webm") == ("opus",)

    assert compatibility.available_containers("h264") == ("mp4", "mkv")
    assert compatibility.available_containers("hevc") == ("mp4", "mkv")
    assert compatibility.available_containers("vp9") == ("mkv", "webm")
    assert compatibility.available_containers("av1") == ("mkv", "webm")

    for container, codecs in (
        ("mp4", ("h264", "hevc")),
        ("mkv", ("h264", "hevc", "vp9", "av1")),
        ("webm", ("vp9", "av1")),
    ):
        for codec in codecs:
            result = compatibility.check_compatibility(container, codec)
            assert result.ok, (container, codec, result.reason)
            assert result.video_codec == codec
            assert result.video_encoder

    for container, audio in (
        ("mp4", "aac"),
        ("mkv", "aac"),
        ("mkv", "opus"),
        ("webm", "opus"),
    ):
        result = compatibility.check_compatibility(container, None, audio)
        assert result.ok, result.reason
        assert result.audio_codec == audio

    assert compatibility.check_compatibility("webm", "h264").ok is False
    assert "WebM" in compatibility.check_compatibility("webm", "h264").reason
    assert compatibility.check_compatibility("mp4", "vp9").ok is False
    assert compatibility.check_compatibility("webm", "vp9", "aac").ok is False
    assert "AAC" in compatibility.check_compatibility("webm", "vp9", "aac").reason

    triple = compatibility.check_compatibility("mkv", "vp9", "opus")
    assert triple.ok
    assert (triple.video_encoder, triple.audio_encoder) == ("vp9enc", "opusenc")


def test_auto_video_codec_and_profile(inventory):
    standard = compatibility.resolve_compatibility("mp4", "auto")
    assert standard.ok and standard.video_codec == "h264"

    high = compatibility.resolve_compatibility("mp4", "auto", profile="high")
    assert high.ok and high.video_codec == "hevc"

    webm = compatibility.resolve_compatibility("webm", "auto", audio_codec="opus")
    assert webm.ok and webm.container == "webm"
    assert webm.video_codec == "vp9"
    assert webm.audio_codec == "opus"

    del inventory.factories["x265enc"]
    compatibility.clear_cache()
    high_fallback = compatibility.resolve_compatibility("mp4", "auto", profile="high")
    assert high_fallback.ok and high_fallback.video_codec == "h264"

    pref = compatibility.resolve_compatibility(
        "mp4", "auto", profile="high", encoder="x264enc"
    )
    assert pref.ok
    assert pref.video_codec == "h264"
    assert pref.video_encoder == "x264enc"

    bad_pref = compatibility.check_compatibility(
        "webm", "auto", encoder="x264enc"
    )
    assert not bad_pref.ok
    assert "x264enc" in bad_pref.reason


def test_fallback_selects_unambiguous_alternative(inventory):
    moved = compatibility.resolve_compatibility("webm", "h264")
    assert moved.ok
    assert moved.container == "mp4"
    assert moved.video_codec == "h264"
    assert moved.adjusted
    assert "WebM" in moved.warning and "MP4" in moved.warning

    audio = compatibility.resolve_compatibility("webm", "vp9", "aac")
    assert audio.ok
    assert audio.container == "webm"
    assert audio.video_codec == "vp9"
    assert audio.audio_codec == "opus"
    assert audio.adjusted
    assert "AAC" in audio.warning and "Opus" in audio.warning

    audio_only = compatibility.resolve_audio("webm", "aac")
    assert audio_only.ok and audio_only.audio_codec == "opus"
    assert audio_only.container == "webm"


def test_missing_plugins_have_clear_russian_reasons(inventory, monkeypatch):
    del inventory.factories["mp4mux"]
    compatibility.clear_cache()
    assert not compatibility.container_available("mp4")
    assert compatibility.available_containers("h264") == ("mkv",)
    result = compatibility.check_compatibility("mp4", "h264", "aac")
    assert not result.ok
    assert "mp4mux" in result.reason and "Не установлен" in result.reason
    assert result.container is None and result.video_codec is None
    resolved = compatibility.resolve_compatibility("mp4", "h264")
    assert resolved.ok and resolved.container == "mkv" and resolved.adjusted

    inventory = FakeInventory(base_factories())
    del inventory.factories["h264parse"]
    _install(monkeypatch, inventory)
    assert "h264" not in compatibility.available_video_codecs("mp4")
    result = compatibility.check_compatibility("mp4", "h264")
    assert not result.ok
    assert "h264parse" in result.reason and "парсер" in result.reason

    inventory = FakeInventory(base_factories())
    del inventory.factories["x264enc"]
    _install(monkeypatch, inventory)
    result = compatibility.check_compatibility("mp4", "h264")
    assert not result.ok
    assert "видеокодировщик" in result.reason.lower()
    assert "x264enc" in result.reason
    assert "h264" not in compatibility.available_video_codecs("mp4")

    inventory = FakeInventory(base_factories())
    for name in ("avenc_aac",):
        del inventory.factories[name]
    _install(monkeypatch, inventory)
    result = compatibility.check_compatibility("mp4", "h264", "aac")
    assert not result.ok
    assert "аудиокодировщик" in result.reason.lower()
    assert "avenc_aac" in result.reason

    inventory = FakeInventory(base_factories())
    del inventory.factories["aacparse"]
    _install(monkeypatch, inventory)
    result = compatibility.check_compatibility("mp4", "h264", "aac")
    assert not result.ok
    assert "aacparse" in result.reason and "парсер" in result.reason

    inventory = FakeInventory(base_factories())
    for name in ("opusenc", "avenc_opus"):
        del inventory.factories[name]
    _install(monkeypatch, inventory)
    result = compatibility.check_compatibility("webm", "vp9", "opus")
    assert not result.ok
    assert "аудиокодировщик" in result.reason.lower()


def test_caps_intersection_not_static_matrix(inventory, monkeypatch):
    inventory.factories["mp4mux"]["video"] = (
        "video/x-vp9,profile=(string){ 0, 1, 2, 3 }"
    )
    compatibility.clear_cache()
    result = compatibility.check_compatibility("mp4", "h264")
    assert not result.ok
    assert "несовместим" in result.reason.lower()
    assert "mp4mux" in result.reason

    inventory = FakeInventory(base_factories())
    inventory.factories["mp4mux"]["audio"] = "audio/x-opus"
    _install(monkeypatch, inventory)
    result = compatibility.check_compatibility("mp4", "h264", "aac")
    assert not result.ok
    assert "несовместим" in result.reason.lower()
    assert "aacparse" in result.reason


def test_muxer_without_audio_pad_reports_reason(monkeypatch):
    fake = FakeInventory(base_factories())
    del fake.factories["mp4mux"]["audio"]
    _install(monkeypatch, fake)
    result = compatibility.check_compatibility("mp4", "h264", "aac")
    assert not result.ok
    assert "аудиовход" in result.reason or "несовместим" in result.reason.lower()


def test_caching_until_clear(inventory):
    class CountingInventory(FakeInventory):
        def __init__(self, factories):
            super().__init__(factories)
            self.calls = 0

        def src_caps(self, name):
            self.calls += 1
            return super().src_caps(name)

    counting = CountingInventory(base_factories())
    compatibility._INVENTORY_FACTORY = lambda: counting
    compatibility.clear_cache()
    try:
        first = compatibility.check_compatibility("mp4", "h264", "aac")
        assert first.ok
        calls = counting.calls
        assert calls > 0
        second = compatibility.check_compatibility("mp4", "h264", "aac")
        assert second.ok
        assert counting.calls == calls
        assert compatibility.available_video_codecs("mp4") == ("h264", "hevc")
        calls_after_available = counting.calls
        assert compatibility.available_video_codecs("mp4") == ("h264", "hevc")
        assert counting.calls == calls_after_available
        assert compatibility.check_compatibility("mp4", "h264", "aac").ok
        assert counting.calls == calls_after_available

        del counting.factories["x264enc"]
        assert compatibility.check_compatibility("mp4", "h264").ok
        compatibility.clear_cache()
        assert not compatibility.check_compatibility("mp4", "h264").ok
    finally:
        compatibility._INVENTORY_FACTORY = None
        compatibility.clear_cache()


def test_encoders_helpers_use_caps_compatibility(monkeypatch):
    fake = FakeInventory(base_factories())
    fake.factories["mp4mux"]["video"] = (
        "video/x-vp9,profile=(string){ 0, 1, 2, 3 }"
    )
    _install(monkeypatch, fake)

    assert encoders.container_available("mp4")
    spec = encoders.compatible_container("h264", "mp4")
    assert spec.key == "mkv"
    assert encoders.audio_codec_for_container("webm", "aac") == "opus"
    assert encoders.audio_encoder_available("aac")

    del fake.factories["aacparse"]
    compatibility.clear_cache()
    assert not encoders.audio_encoder_available("aac")
    with pytest.raises(PipelineError) as error:
        encoders.audio_codec_for_container("mp4", "aac")
    assert "aacparse" in str(error.value)


def test_select_mux_sink_caps_handles_request_pads():
    ensure_gst()

    class Template:
        def __init__(self, name, caps_text):
            self.direction = Gst.PadDirection.SINK
            self.presence = Gst.PadPresence.REQUEST
            self.name_template = name
            self._caps = caps_text

        def get_caps(self):
            return _caps(self._caps)

    templates = [
        Template("video_%u", "video/x-h264,stream-format=(string)avc"),
        Template("audio_%u", "audio/mpeg,mpegversion=(int)4"),
        Template("subtitle_%u", "text/x-raw"),
    ]
    video = compatibility._select_mux_sink_caps(templates, "video")
    audio = compatibility._select_mux_sink_caps(templates, "audio")
    assert video is not None and video.to_string().startswith("video/x-h264")
    assert audio is not None and audio.to_string().startswith("audio/mpeg")
    assert compatibility._select_mux_sink_caps(templates, "unknown") is None

    generic = [Template("sink", "video/x-vp9; audio/x-opus")]
    assert compatibility._select_mux_sink_caps(generic, "video") is not None
    assert compatibility._select_mux_sink_caps(generic, "audio") is not None


def test_real_gstreamer_environment(monkeypatch):
    monkeypatch.setattr(
        compatibility, "_INVENTORY_FACTORY", compatibility._SystemInventory
    )
    compatibility.clear_cache()
    try:
        factories = {
            name: Gst.ElementFactory.find(name) is not None
            for name in (
                "mp4mux",
                "matroskamux",
                "webmmux",
                "x264enc",
                "x265enc",
                "vp9enc",
                "av1enc",
                "aomenc",
                "h264parse",
                "h265parse",
                "vp9parse",
                "av1parse",
                "avenc_aac",
                "opusenc",
                "aacparse",
                "opusparse",
            )
        }
        if not factories["mp4mux"]:
            pytest.skip("mp4mux не установлен")
        if factories["x264enc"] and factories["h264parse"]:
            assert compatibility.check_compatibility("mp4", "h264").ok
        if factories["x265enc"] and factories["h265parse"]:
            assert compatibility.check_compatibility("mp4", "hevc").ok
            if factories["matroskamux"]:
                assert compatibility.check_compatibility("mkv", "hevc").ok
        if (
            factories["matroskamux"]
            and factories["vp9enc"]
            and factories["vp9parse"]
        ):
            assert compatibility.check_compatibility("mkv", "vp9").ok
        if (
            factories["webmmux"]
            and factories["vp9enc"]
            and factories["vp9parse"]
        ):
            assert compatibility.check_compatibility("webm", "vp9").ok
        av1_encoder = factories["av1enc"] or factories["aomenc"]
        if factories["matroskamux"] and av1_encoder and factories["av1parse"]:
            assert compatibility.check_compatibility("mkv", "av1").ok
        if factories["webmmux"] and av1_encoder and factories["av1parse"]:
            assert compatibility.check_compatibility("webm", "av1").ok
        if (
            factories["mp4mux"]
            and factories["x264enc"]
            and factories["h264parse"]
            and factories["avenc_aac"]
            and factories["aacparse"]
        ):
            assert compatibility.check_compatibility("mp4", "h264", "aac").ok
        if (
            factories["matroskamux"]
            and factories["vp9enc"]
            and factories["vp9parse"]
            and factories["opusenc"]
            and factories["opusparse"]
        ):
            assert compatibility.check_compatibility("mkv", "vp9", "opus").ok
        if (
            factories["webmmux"]
            and factories["vp9enc"]
            and factories["vp9parse"]
            and factories["opusenc"]
            and factories["opusparse"]
        ):
            assert compatibility.check_compatibility("webm", "vp9", "opus").ok
        assert compatibility.check_compatibility("webm", "h264").ok is False
    finally:
        compatibility.clear_cache()


def test_auto_video_codec_offers_containers_for_all_auto_codecs(inventory):
    assert compatibility.available_containers("auto") == ("mp4", "mkv", "webm")
    # Явный кодировщик фиксирует кодек и ограничивает список контейнеров.
    assert compatibility.available_containers("auto", encoder="x264enc") == (
        "mp4",
        "mkv",
    )
    del inventory.factories["x264enc"]
    compatibility.clear_cache()
    assert compatibility.available_containers("auto") == ("mp4", "mkv", "webm")
