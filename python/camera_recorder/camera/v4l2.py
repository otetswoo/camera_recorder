"""Прямой доступ к V4L2 без v4l2-ctl: режимы и элементы управления."""

from __future__ import annotations
from ..i18n import _

import ctypes
import fcntl
import logging
import os
import re
import struct
from dataclasses import dataclass

log = logging.getLogger(__name__)

VIDIOC_QUERYCAP = 0x80685600
VIDIOC_ENUM_FMT = 0xC0405602
VIDIOC_ENUM_FRAMESIZES = 0xC02C564A
VIDIOC_ENUM_FRAMEINTERVALS = 0xC030564B
VIDIOC_QUERYCTRL = 0xC0445624
VIDIOC_G_CTRL = 0xC008561B
VIDIOC_S_CTRL = 0xC008561C

V4L2_CAP_VIDEO_CAPTURE = 0x00000001
V4L2_CAP_VIDEO_CAPTURE_MPLANE = 0x00001000
V4L2_CAP_META_CAPTURE = 0x00800000

V4L2_CID_FOCUS_ABSOLUTE = 0x009A090A
V4L2_CID_FOCUS_AUTO = 0x009A090C

V4L2_CTRL_FLAG_DISABLED = 0x00000400
V4L2_CTRL_FLAG_READ_ONLY = 0x00000001
V4L2_CTRL_FLAG_INACTIVE = 0x00001000
V4L2_CTRL_TYPE_INTEGER = 1
V4L2_CTRL_TYPE_BOOLEAN = 2
V4L2_CTRL_TYPE_MENU = 3

V4L2_FRMSIZE_TYPE_DISCRETE = 1
V4L2_FRMSIZE_TYPE_STEPWISE = 2
V4L2_FRMIVAL_TYPE_DISCRETE = 1
V4L2_FRMIVAL_TYPE_STEPWISE = 2

_RAW_FORMATS = {
    "YUYV",
    "YUY2",
    "UYVY",
    "NV12",
    "NV21",
    "YU12",
    "YV12",
    "I420",
    "RGB3",
    "BGR3",
    "GREY",
    "Y8  ",
}


class V4L2Error(OSError):
    pass


class _Capability(ctypes.Structure):
    _fields_ = [
        ("driver", ctypes.c_char * 16),
        ("card", ctypes.c_char * 32),
        ("bus_info", ctypes.c_char * 32),
        ("version", ctypes.c_uint32),
        ("capabilities", ctypes.c_uint32),
        ("device_caps", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 3),
    ]


class _FmtDesc(ctypes.Structure):
    _fields_ = [
        ("index", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("description", ctypes.c_char * 32),
        ("pixelformat", ctypes.c_uint32),
        ("mbus_code", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 3),
    ]


class _DiscreteSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_uint32), ("height", ctypes.c_uint32)]


class _StepwiseSize(ctypes.Structure):
    _fields_ = [
        ("min_width", ctypes.c_uint32),
        ("max_width", ctypes.c_uint32),
        ("step_width", ctypes.c_uint32),
        ("min_height", ctypes.c_uint32),
        ("max_height", ctypes.c_uint32),
        ("step_height", ctypes.c_uint32),
    ]


class _SizeUnion(ctypes.Union):
    _fields_ = [("discrete", _DiscreteSize), ("stepwise", _StepwiseSize)]


class _FrameSizeEnum(ctypes.Structure):
    _fields_ = [
        ("index", ctypes.c_uint32),
        ("pixel_format", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("size", _SizeUnion),
        ("reserved", ctypes.c_uint32 * 2),
    ]


class _DiscreteInterval(ctypes.Structure):
    _fields_ = [("numerator", ctypes.c_uint32), ("denominator", ctypes.c_uint32)]


class _StepwiseInterval(ctypes.Structure):
    _fields_ = [
        ("min_interval", ctypes.c_uint32),
        ("max_interval", ctypes.c_uint32),
        ("step_interval", ctypes.c_uint32),
    ]


class _IntervalUnion(ctypes.Union):
    _fields_ = [("discrete", _DiscreteInterval), ("stepwise", _StepwiseInterval)]


class _FrameIntervalEnum(ctypes.Structure):
    _fields_ = [
        ("index", ctypes.c_uint32),
        ("pixel_format", ctypes.c_uint32),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("interval", _IntervalUnion),
        ("reserved", ctypes.c_uint32 * 2),
    ]


class _QueryCtrl(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("name", ctypes.c_char * 32),
        ("minimum", ctypes.c_int32),
        ("maximum", ctypes.c_int32),
        ("step", ctypes.c_int32),
        ("default_value", ctypes.c_int32),
        ("flags", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 2),
    ]


class _Control(ctypes.Structure):
    _fields_ = [("id", ctypes.c_uint32), ("value", ctypes.c_int32)]


@dataclass(frozen=True)
class VideoMode:
    width: int
    height: int
    fps: int
    mjpeg: bool = False
    format: str = ""

    def __post_init__(self) -> None:
        code = self.format.strip().upper() or ("MJPG" if self.mjpeg else "YUYV")
        if code in ("JPEG", "MJPG"):
            code = "MJPG"
        if code == "YUY2":
            code = "YUYV"
        is_mjpeg = code == "MJPG"
        if self.mjpeg and not is_mjpeg:
            code = "MJPG"
            is_mjpeg = True
        object.__setattr__(self, "format", code)
        object.__setattr__(self, "mjpeg", is_mjpeg)

    @property
    def pixels(self) -> int:
        return self.width * self.height

    @property
    def label(self) -> str:
        return f"{self.width}×{self.height}@{self.fps} {self.format}"

    @property
    def resolution_label(self) -> str:
        return f"{self.width}×{self.height}"


@dataclass
class FocusControl:
    id: int
    name: str
    kind: int
    minimum: int
    maximum: int
    step: int
    default_value: int
    flags: int
    value: int | None = None

    @property
    def is_boolean(self) -> bool:
        return self.kind == V4L2_CTRL_TYPE_BOOLEAN

    @property
    def is_integer(self) -> bool:
        return self.kind == V4L2_CTRL_TYPE_INTEGER

    @property
    def inactive(self) -> bool:
        return bool(self.flags & V4L2_CTRL_FLAG_INACTIVE)

    @property
    def read_only(self) -> bool:
        return bool(self.flags & V4L2_CTRL_FLAG_READ_ONLY)

    @property
    def percent(self) -> float:
        if self.value is None:
            return 0.0
        span = max(1, self.maximum - self.minimum)
        return max(0.0, min(100.0, (self.value - self.minimum) / span * 100.0))

    def value_for_percent(self, percent: float) -> int:
        span = max(1, self.maximum - self.minimum)
        raw = self.minimum + span * max(0.0, min(100.0, percent)) / 100.0
        step = max(1, self.step)
        value = max(self.minimum, min(self.maximum, int(round(raw))))
        aligned = self.minimum + ((value - self.minimum + step // 2) // step) * step
        return max(self.minimum, min(self.maximum, aligned))


@dataclass
class FocusCapabilities:
    auto: FocusControl | None = None
    absolute: FocusControl | None = None
    error: str | None = None

    @property
    def supported(self) -> bool:
        return self.auto is not None or self.absolute is not None

    @property
    def auto_enabled(self) -> bool | None:
        if self.auto is None or self.auto.value is None:
            return None
        return self.auto.value != 0

    @property
    def absolute_value(self) -> int | None:
        return self.absolute.value if self.absolute else None

    def describe(self) -> str:
        if self.error:
            return _('фокус: ошибка чтения ({})').format(self.error)
        auto = _('нет')
        if self.auto:
            auto = f"{self.auto.name}={self.auto.value}"
        manual = _('нет')
        if self.absolute:
            suffix = _(', неактивен') if self.absolute.inactive else ""
            manual = (
                _('{} ({}..{}, шаг {}, текущее {}{})').format(self.absolute.name, self.absolute.minimum, self.absolute.maximum, self.absolute.step, self.absolute.value, suffix)
            )
        return _('фокус: авто {}; ручной {}').format(auto, manual)


@dataclass(frozen=True)
class Capability:
    driver: str
    card: str
    bus_info: str
    capabilities: int
    device_caps: int

    @property
    def is_capture(self) -> bool:
        caps = self.device_caps or self.capabilities
        return bool(caps & (V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_VIDEO_CAPTURE_MPLANE))

    @property
    def is_metadata(self) -> bool:
        caps = self.device_caps or self.capabilities
        return bool(caps & V4L2_CAP_META_CAPTURE) and not self.is_capture


def _open(path: str, writable: bool = False) -> int:
    flags = os.O_RDWR if writable else os.O_RDONLY
    flags |= os.O_CLOEXEC | os.O_NONBLOCK
    return os.open(path, flags)


def _call(fd: int, request: int, obj: ctypes.Structure) -> ctypes.Structure:
    size = ctypes.sizeof(obj)
    buffer = ctypes.create_string_buffer(bytes(obj), size)
    fcntl.ioctl(fd, request, buffer, True)
    return type(obj).from_buffer_copy(buffer)


def _decode(value: bytes) -> str:
    return value.split(b"\0", 1)[0].decode("utf-8", "replace").strip()


def query_capability(path: str) -> Capability:
    fd = _open(path)
    try:
        struct_ = _Capability()
        result = _call(fd, VIDIOC_QUERYCAP, struct_)
    finally:
        os.close(fd)
    return Capability(
        driver=_decode(result.driver),
        card=_decode(result.card),
        bus_info=_decode(result.bus_info),
        capabilities=int(result.capabilities),
        device_caps=int(result.device_caps),
    )


def _fourcc(pixelformat: int) -> str:
    return struct.pack("<I", pixelformat).decode("latin1")


def _enum_formats(fd: int, capture_type: int) -> list[tuple[int, str, bool]]:
    formats: list[tuple[int, str, bool]] = []
    for index in range(64):
        desc = _FmtDesc(index=index, type=capture_type)
        try:
            desc = _call(fd, VIDIOC_ENUM_FMT, desc)
        except OSError:
            break
        code = _fourcc(int(desc.pixelformat)).strip().upper()
        if code in ("MJPG", "JPEG"):
            formats.append((int(desc.pixelformat), "MJPG", True))
        elif code in _RAW_FORMATS:
            formats.append((int(desc.pixelformat), code, False))
    return formats


def _standard_sizes(min_w: int, max_w: int, min_h: int, max_h: int) -> list[tuple[int, int]]:
    pairs = [(min_w, min_h), (max_w, max_h), (640, 480), (800, 600), (1280, 720), (1920, 1080), (2560, 1440), (3840, 2160)]
    result: list[tuple[int, int]] = []
    for width, height in pairs:
        if min_w <= width <= max_w and min_h <= height <= max_h:
            result.append((width, height))
    return result or [(min_w, min_h)]


def _frame_sizes(fd: int, pixelformat: int, capture_type: int) -> list[tuple[int, int]]:
    sizes: list[tuple[int, int]] = []
    for index in range(128):
        request = _FrameSizeEnum()
        request.index = index
        request.pixel_format = pixelformat
        request.type = capture_type
        try:
            result = _call(fd, VIDIOC_ENUM_FRAMESIZES, request)
        except OSError:
            break
        if result.type == V4L2_FRMSIZE_TYPE_DISCRETE:
            width, height = int(result.size.discrete.width), int(result.size.discrete.height)
            if width > 0 and height > 0:
                sizes.append((width, height))
        elif result.type == V4L2_FRMSIZE_TYPE_STEPWISE:
            step = result.size.stepwise
            sizes.extend(
                _standard_sizes(
                    int(step.min_width), int(step.max_width), int(step.min_height), int(step.max_height)
                )
            )
            break
        else:
            break
    return list(dict.fromkeys(sizes))


def _fps_values(fd: int, pixelformat: int, width: int, height: int, capture_type: int) -> list[int]:
    values: list[int] = []
    for index in range(64):
        request = _FrameIntervalEnum()
        request.index = index
        request.pixel_format = pixelformat
        request.width = width
        request.height = height
        request.type = capture_type
        try:
            result = _call(fd, VIDIOC_ENUM_FRAMEINTERVALS, request)
        except OSError:
            break
        if result.type == V4L2_FRMIVAL_TYPE_DISCRETE:
            numerator = int(result.interval.discrete.numerator)
            denominator = int(result.interval.discrete.denominator)
            if numerator > 0 and denominator > 0:
                fps = int(round(denominator / numerator))
                if 1 <= fps <= 120:
                    values.append(fps)
        elif result.type == V4L2_FRMIVAL_TYPE_STEPWISE:
            step = result.interval.stepwise
            if step.min_interval > 0 and step.max_interval > 0:
                max_fps = int(round(1_000_000 / step.min_interval))
                min_fps = int(round(1_000_000 / step.max_interval))
                for candidate in (10, 15, 20, 25, 30, 50, 60, 90, 120):
                    if min_fps <= candidate <= max_fps:
                        values.append(candidate)
            break
        else:
            break
    return sorted(set(values))


def _caps_numbers(text: str, field: str) -> list[int]:
    match = re.search(rf"{field}=\((?:int|uint)\)(\{{[^}}]*\}}|-?\d+)", text)
    if not match:
        return []
    raw = match.group(1)
    return [int(value) for value in re.findall(r"-?\d+", raw)]


def _caps_fps(text: str) -> list[int]:
    match = re.search(r"framerate=\(fraction\)(\{[^}]*\}|\d+/\d+)", text)
    if not match:
        return []
    values: list[int] = []
    for numerator, denominator in re.findall(r"(\d+)/(\d+)", match.group(1)):
        try:
            fps = int(round(int(numerator) / int(denominator)))
        except (ZeroDivisionError, ValueError):
            continue
        if 1 <= fps <= 120:
            values.append(fps)
    return values


def _caps_pixel_format(structure, text: str) -> str:
    raw = ""
    try:
        value = structure.get_value("format")
        if isinstance(value, str):
            raw = value
    except Exception:  # noqa: BLE001 - старые версии GStreamer
        raw = ""
    if not raw:
        match = re.search(r"format=\(string\)([A-Za-z0-9_]+)", text)
        if match:
            raw = match.group(1)
    if raw.upper() == "DMA_DRM":
        try:
            drm = structure.get_value("drm-format")
            if isinstance(drm, str):
                raw = drm
        except Exception:  # noqa: BLE001
            raw = ""
        if not raw or raw.upper() == "DMA_DRM":
            match = re.search(r"drm-format=\(string\)([A-Za-z0-9_]+)", text)
            if match:
                raw = match.group(1)
    mapped = {
        "YUY2": "YUYV",
        "I420": "YU12",
        "YV12": "YV12",
        "NV12": "NV12",
        "NV21": "NV21",
        "UYVY": "UYVY",
        "RGB": "RGB3",
        "BGR": "BGR3",
        "GRAY8": "GREY",
    }
    return mapped.get(raw.upper(), raw.upper() or "YUYV")


def _modes_from_caps(path: str) -> list[VideoMode]:
    """Режимы из caps v4l2src — они совпадают с реальной переговоркой pipeline."""
    try:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
    except (ImportError, ValueError):
        return []
    try:
        if not Gst.is_initialized():
            Gst.init(None)
        source = Gst.ElementFactory.make("v4l2src", "caps-probe")
        pipeline = Gst.Pipeline.new("caps-probe")
        if source is None:
            return []
        pipeline.add(source)
        source.set_property("device", path)
        if source.set_state(Gst.State.READY) == Gst.StateChangeReturn.FAILURE:
            pipeline.set_state(Gst.State.NULL)
            return []
        pad = source.get_static_pad("src")
        caps = pad.query_caps(None) if pad is not None else None
        modes: list[VideoMode] = []
        if caps is not None:
            for index in range(caps.get_size()):
                structure = caps.get_structure(index)
                text = structure.to_string()
                name = structure.get_name()
                if name not in ("video/x-raw", "image/jpeg"):
                    continue
                mjpeg = name == "image/jpeg"
                pixel_format = "MJPG" if mjpeg else _caps_pixel_format(structure, text)
                widths = _caps_numbers(text, "width")
                heights = _caps_numbers(text, "height")
                rates = _caps_fps(text) or [30]
                for width in widths:
                    for height in heights:
                        for fps in rates:
                            if width > 0 and height > 0:
                                modes.append(VideoMode(width, height, fps, mjpeg, pixel_format))
        pipeline.set_state(Gst.State.NULL)
        unique = {
            (mode.width, mode.height, mode.fps, mode.mjpeg, mode.format): mode for mode in modes
        }
        return sorted(
            unique.values(),
            key=lambda mode: (mode.width, mode.height, mode.fps, mode.format),
        )
    except Exception as error:  # noqa: BLE001 - discovery не должен падать
        log.debug("%s: caps probe не удался: %s", path, error)
        return []


def enumerate_modes(path: str) -> list[VideoMode]:
    """Перечисляет режимы, которые реально согласует v4l2src; ioctl — резерв."""
    from_caps = _modes_from_caps(path)
    if from_caps:
        return from_caps
    modes: list[VideoMode] = []
    try:
        capability = query_capability(path)
        capture_type = 9 if capability.device_caps & V4L2_CAP_VIDEO_CAPTURE_MPLANE else 1
        fd = _open(path)
    except OSError as error:
        log.debug("не удалось открыть %s для перечисления режимов: %s", path, error)
        return _modes_from_caps(path)
    try:
        for pixelformat, code, mjpeg in _enum_formats(fd, capture_type):
            for width, height in _frame_sizes(fd, pixelformat, capture_type):
                rates = _fps_values(fd, pixelformat, width, height, capture_type)
                if not rates:
                    rates = [30]
                for fps in rates:
                    modes.append(VideoMode(width, height, fps, mjpeg, code))
    except OSError as error:
        log.debug("%s: перечисление V4L2 не удалось: %s", path, error)
    finally:
        os.close(fd)
    unique = {mode: mode for mode in modes}
    if unique:
        return sorted(
            unique.values(),
            key=lambda mode: (mode.width, mode.height, mode.fps, mode.format),
        )
    return _modes_from_caps(path)


def _query_control(fd: int, control_id: int) -> FocusControl | None:
    query = _QueryCtrl()
    query.id = control_id
    try:
        result = _call(fd, VIDIOC_QUERYCTRL, query)
    except OSError:
        return None
    if result.flags & V4L2_CTRL_FLAG_DISABLED:
        return None
    value: int | None = None
    try:
        control = _Control(id=control_id, value=0)
        control = _call(fd, VIDIOC_G_CTRL, control)
        value = int(control.value)
    except OSError:
        value = None
    return FocusControl(
        id=int(result.id),
        name=_decode(result.name),
        kind=int(result.type),
        minimum=int(result.minimum),
        maximum=int(result.maximum),
        step=max(1, int(result.step)),
        default_value=int(result.default_value),
        flags=int(result.flags),
        value=value,
    )


def focus_capabilities(path: str) -> FocusCapabilities:
    try:
        fd = _open(path, writable=True)
    except OSError as error:
        return FocusCapabilities(error=str(error))
    try:
        auto = _query_control(fd, V4L2_CID_FOCUS_AUTO)
        absolute = _query_control(fd, V4L2_CID_FOCUS_ABSOLUTE)
    finally:
        os.close(fd)
    return FocusCapabilities(auto=auto, absolute=absolute)


def _set_control(fd: int, control_id: int, value: int) -> None:
    control = _Control(id=control_id, value=value)
    try:
        _call(fd, VIDIOC_S_CTRL, control)
    except OSError as error:
        if error.errno == 16:  # EBUSY
            raise V4L2Error(error.errno, _('камера занята: остановите запись и повторите')) from error
        if error.errno in (1, 13):  # EPERM/EACCES
            raise V4L2Error(error.errno, _('нет доступа к управлению камерой')) from error
        if error.errno == 22:  # EINVAL
            raise V4L2Error(error.errno, _('камера отклонила значение фокуса')) from error
        raise


def set_auto_focus(path: str, enabled: bool) -> None:
    fd = _open(path, writable=True)
    try:
        if _query_control(fd, V4L2_CID_FOCUS_AUTO) is None:
            raise V4L2Error(95, _('камера не поддерживает переключение автофокуса'))
        _set_control(fd, V4L2_CID_FOCUS_AUTO, 1 if enabled else 0)
    finally:
        os.close(fd)


def set_absolute_focus(path: str, value: int) -> None:
    fd = _open(path, writable=True)
    try:
        control = _query_control(fd, V4L2_CID_FOCUS_ABSOLUTE)
        if control is None:
            raise V4L2Error(95, _('камера не поддерживает ручной фокус'))
        _set_control(fd, V4L2_CID_FOCUS_ABSOLUTE, max(control.minimum, min(control.maximum, value)))
    finally:
        os.close(fd)


def describe_controls(path: str) -> str:
    return focus_capabilities(path).describe()
