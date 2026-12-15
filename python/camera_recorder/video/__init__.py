"""Видео: GStreamer, кодировщики, профили, предпросмотр и запись."""

from .encoders import EncoderInfo, detect, select, select_auto, verify_all
from .preview import PreviewPipeline
from .profiles import ModePlan, PROFILE_ORDER, PROFILES, build_plan, plan_mode
from .recording import Recorder, RecordingError, RecordingOptions

__all__ = [
    "EncoderInfo",
    "ModePlan",
    "PROFILES",
    "PROFILE_ORDER",
    "PreviewPipeline",
    "Recorder",
    "RecordingError",
    "RecordingOptions",
    "build_plan",
    "detect",
    "plan_mode",
    "select",
    "select_auto",
    "verify_all",
]
