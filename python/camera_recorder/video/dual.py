"""Композиция двух камер: основная и фронтальная с рамкой-маской."""

from __future__ import annotations
from ..i18n import _

import logging
from dataclasses import dataclass

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

try:
    import cairo  # type: ignore
except Exception:  # noqa: BLE001 - без pycairo маска не рисуется, но прямоугольный оверлей работает
    cairo = None

from ..camera.device import CameraDevice
from ..camera.screen import ScreenCapture, create_screen_capture
from ..effects.background_blur import BackgroundBlurWorker, BlurSettings
from ..front_mask import (
    DEFAULT_MASK_SIZE,
    MASK_CIRCLE,
    MASK_RECTANGLE,
    MASK_ROUNDED,
    normalize_mask,
    normalize_mask_position,
    normalize_mask_size,
)
from .pipeline import PipelineError, add_all, caps, capture_caps_string, make
from .profiles import ModePlan, ModeSelectionError, plan_mode

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipGeometry:
    width: int
    height: int
    xpos: int
    ypos: int

    @property
    def square(self) -> bool:
        return self.width == self.height


@dataclass
class DualComposition:
    output_tee: Gst.Element
    compositor: Gst.Element
    front_source: Gst.Element
    front_caps: Gst.Element
    overlay: Gst.Element
    geometry: PipGeometry
    front_plan: ModePlan
    front_worker: BackgroundBlurWorker | None = None
    front_screen_capture: ScreenCapture | None = None


def secondary_plan(
    front_camera: CameraDevice,
    primary_plan: ModePlan,
    *,
    preferred_width: int | None = None,
    preferred_height: int | None = None,
    max_fps: int | None = None,
) -> ModePlan:
    """Подбирает режим фронтальной камеры для небольшого оверлея в углу.

    По умолчанию сохраняется прежний выбор 640×480 под FPS основной камеры.
    Для оверлея передаются его размеры и ограничение FPS: тогда камера
    захватывает минимально достаточное разрешение и не тратит ресурсы на
    полноразмерный поток, который всё равно уменьшается перед композитором.
    """
    fps = max(1, int(primary_plan.target_fps))
    if max_fps is not None:
        fps = max(1, min(fps, int(max_fps)))
    if getattr(front_camera, "is_screen", False):
        return ModePlan(1280, 720, fps, fps, False, "YUYV")
    if not front_camera.modes:
        raise PipelineError(
            _('Фронтальная камера {} не сообщила доступные режимы').format(front_camera.name)
        )
    width = 640
    height = 480
    if preferred_width is not None and preferred_height is not None:
        width = max(160, min(640, int(preferred_width)))
        height = max(120, min(480, int(preferred_height)))
    try:
        return plan_mode(
            front_camera.modes,
            width,
            height,
            fps,
        )
    except (ModeSelectionError, ValueError) as error:
        raise PipelineError(
            _('Не удалось подобрать режим фронтальной камеры {}: {}').format(front_camera.name, error)
        ) from error


def pip_geometry(
    main_width: int,
    main_height: int,
    mask_id: str,
    position: str | None = None,
    size_percent: int | float | None = None,
) -> PipGeometry:
    """Позиция и размер оверлея в кадре основной камеры."""
    main_width = max(160, int(main_width))
    main_height = max(120, int(main_height))
    mask = normalize_mask(mask_id)
    place = normalize_mask_position(position)
    size = normalize_mask_size(size_percent if size_percent is not None else DEFAULT_MASK_SIZE)
    ratio = size / 100.0
    margin = max(8, round(min(main_width, main_height) * 0.03))
    max_width = max(64, main_width - 2 * margin)
    max_height = max(48, main_height - 2 * margin)
    if mask == MASK_CIRCLE:
        side = max(48, round(min(main_width, main_height) * ratio))
        side = min(side, max_width, max_height)
        width = height = side
    else:
        # Прямоугольник и скруглённый прямоугольник — 4:3, как у веб-камеры.
        width = min(max(64, round(main_width * ratio)), max_width)
        height = max(48, round(width * 3 / 4))
        if height > max_height:
            height = max_height
            width = min(max_width, max(64, round(height * 4 / 3)))
    if place.endswith("-left"):
        xpos = margin
    elif place.endswith("-center"):
        xpos = max(0, (main_width - width) // 2)
    else:
        xpos = main_width - width - margin
    if place.startswith("bottom"):
        ypos = main_height - height - margin
    else:
        ypos = margin
    xpos = max(0, min(main_width - width, xpos))
    ypos = max(0, min(main_height - height, ypos))
    return PipGeometry(width, height, xpos, ypos)


def _crop_values(src_w: int, src_h: int, dst_w: int, dst_h: int) -> tuple[int, int, int, int]:
    """Центральный кроп под пропорции оверлея: (left, right, top, bottom)."""
    if src_w <= 0 or src_h <= 0 or dst_w <= 0 or dst_h <= 0:
        return 0, 0, 0, 0
    target_aspect = dst_w / dst_h
    source_aspect = src_w / src_h
    if source_aspect > target_aspect:
        crop_w = min(src_w - 1, max(0, round(src_h * target_aspect)))
        total = max(0, src_w - crop_w)
        left = total // 2
        return left, total - left, 0, 0
    crop_h = min(src_h - 1, max(0, round(src_w / target_aspect)))
    total = max(0, src_h - crop_h)
    top = total // 2
    return 0, 0, top, total - top


def _rounded_rect(ctx, x: float, y: float, w: float, h: float, radius: float) -> None:
    radius = max(0.0, min(radius, w / 2, h / 2))
    ctx.new_sub_path()
    ctx.arc(x + w - radius, y + radius, radius, -1.5707963267948966, 0)
    ctx.arc(x + w - radius, y + h - radius, radius, 0, 1.5707963267948966)
    ctx.arc(x + radius, y + h - radius, radius, 1.5707963267948966, 3.141592653589793)
    ctx.arc(x + radius, y + radius, radius, 3.141592653589793, 4.71238898038469)
    ctx.close_path()


def _draw_mask(overlay: Gst.Element, ctx, width: int, height: int, mask_id: str) -> None:
    if cairo is None:
        return
    mask = normalize_mask(mask_id)
    if width <= 0 or height <= 0:
        return
    if mask == MASK_RECTANGLE:
        return
    w, h = float(width), float(height)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.rectangle(0, 0, w, h)
    if mask == MASK_CIRCLE:
        ctx.arc(w / 2, h / 2, min(w, h) / 2, 0, 6.283185307179586)
    else:
        _rounded_rect(ctx, 0, 0, w, h, min(w, h) * 0.14)
    ctx.fill()
    ctx.restore()


def attach_dual_compositor(
    pipeline: Gst.Pipeline,
    primary_tee: Gst.Element,
    main_width: int,
    main_height: int,
    main_fps: int,
    front_camera: CameraDevice,
    mask_id: str,
    *,
    test_pattern: bool = False,
    prefix: str = "dual-",
    front_blur: BlurSettings | None = None,
    front_restore_token: str | None = None,
    front_mask_position: str | None = None,
    front_mask_size: int | float | None = None,
    front_width: int | None = None,
    front_height: int | None = None,
    front_fps: int | None = None,
    compact_front: bool = False,
    cancel_event=None,
) -> DualComposition:
    """Добавляет compositor и ветвь фронтальной камеры поверх основного tee.

    Возвращает выходной tee, к которому подключаются ветви предпросмотра/записи.
    """
    main_width = max(2, int(main_width))
    main_height = max(2, int(main_height))
    main_fps = max(1, int(main_fps))
    mask = normalize_mask(mask_id)
    geometry = pip_geometry(main_width, main_height, mask, front_mask_position, front_mask_size)
    effective_front_blur = front_blur
    if (
        front_blur is not None
        and front_blur.enabled
        and compact_front
        and front_blur.quality != "performance"
    ):
        # Маленькое окно камеры в углу экрана не требует полного качества
        # размытия: редкое обновление маски заметно снижает нагрузку на CPU.
        effective_front_blur = BlurSettings(
            strength=front_blur.strength,
            quality="performance",
            softness=front_blur.softness,
        )
    try:
        if (
            front_width
            and front_height
            and not getattr(front_camera, "is_screen", False)
            and front_camera.modes
        ):
            requested_fps = int(front_fps) if front_fps else max(1, min(main_fps, 24))
            try:
                front_plan = plan_mode(
                    front_camera.modes,
                    int(front_width),
                    int(front_height),
                    requested_fps,
                )
            except (ModeSelectionError, ValueError) as error:
                raise PipelineError(
                    _('Не удалось подобрать режим фронтальной камеры {}: {}').format(
                        front_camera.name, error
                    )
                ) from error
        else:
            front_plan = secondary_plan(
                front_camera,
                ModePlan(main_width, main_height, main_fps, main_fps),
                preferred_width=geometry.width,
                preferred_height=geometry.height,
                max_fps=int(front_fps) if front_fps else (24 if compact_front else 15),
            )
    except PipelineError:
        raise
    analysis_fps = min(main_fps, max(1, int(front_plan.target_fps)))
    log.info(
        "фронтальная камера: %s, план %s, оверлей %s×%s, обработка %s fps%s%s",
        front_camera.name,
        front_plan.label,
        geometry.width,
        geometry.height,
        analysis_fps,
        ", экономия CPU" if compact_front else "",
        ", качество размытия performance" if effective_front_blur is not None and effective_front_blur is not front_blur else "",
    )
    # Для основной ветви важен только FPS; план передан корректный выше.

    main_queue = make(
        "queue",
        prefix + "primary-queue",
        max_size_buffers=4,
        max_size_bytes=0,
        max_size_time=0,
        leaky=2,
    )
    main_convert = make("videoconvert", prefix + "primary-convert")
    compositor = make(
        "compositor",
        prefix + "compositor",
        background=0,
        zero_size_is_unscaled=False,
    )
    output_caps = make(
        "capsfilter",
        prefix + "output-caps",
        caps=caps(f"video/x-raw,width={main_width},height={main_height},framerate={main_fps}/1"),
    )
    output_tee = make("tee", prefix + "output-tee")

    front_screen = None
    if getattr(front_camera, "is_screen", False) and not test_pattern:
        front_screen = create_screen_capture(
            front_plan,
            prefix=prefix + "front-screen-",
            name_prefix=prefix + "front",
            restore_token=front_restore_token,
            cancel_event=cancel_event,
        )
        capture_elements: list[Gst.Element] = list(front_screen.elements)
        front_source = front_screen.elements[0]
        front_caps = front_screen.output
    else:
        if test_pattern:
            front_source = make("videotestsrc", prefix + "front-source", is_live=True, pattern="ball")
        else:
            front_source = make(
                "v4l2src", prefix + "front-source", device=front_camera.path, do_timestamp=True
            )
        front_caps = make(
            "capsfilter",
            prefix + "front-caps",
            caps=caps(
                capture_caps_string(
                    front_plan.width,
                    front_plan.height,
                    front_plan.capture_fps,
                    front_plan.format,
                    front_plan.mjpeg,
                )
            ),
        )
        capture_elements = [front_source, front_caps]
        if front_plan.mjpeg:
            capture_elements.append(make("jpegdec", prefix + "front-jpeg"))
        capture_elements.append(make("videoconvert", prefix + "front-convert"))
        if front_plan.target_fps != front_plan.capture_fps:
            capture_elements.append(make("videorate", prefix + "front-capture-rate"))
            capture_elements.append(
                make(
                    "capsfilter",
                    prefix + "front-capture-rate-caps",
                    caps=caps(f"video/x-raw,framerate={front_plan.target_fps}/1"),
                )
            )
    left, right, top, bottom = _crop_values(
        front_plan.width, front_plan.height, geometry.width, geometry.height
    )
    def build_layout(fps: int) -> list[Gst.Element]:
        items: list[Gst.Element] = []
        if left or right or top or bottom:
            items.append(
                make(
                    "videocrop",
                    prefix + "front-crop",
                    left=left,
                    right=right,
                    top=top,
                    bottom=bottom,
                )
            )
        items.extend(
            [
                make("videoscale", prefix + "front-scale"),
                make("videorate", prefix + "front-rate"),
                make(
                    "capsfilter",
                    prefix + "front-size",
                    caps=caps(
                        f"video/x-raw,width={geometry.width},height={geometry.height},"
                        f"framerate={fps}/1"
                    ),
                ),
            ]
        )
        return items

    overlay = None
    if cairo is not None:
        overlay = make(
            "cairooverlay",
            prefix + "mask-overlay",
            draw_on_transparent_surface=False,
        )
    elif cairo is None:
        log.warning("pycairo недоступен: рамка-маска фронтальной камеры не рисуется")
    front_queue = make(
        "queue",
        prefix + "front-queue",
        max_size_buffers=4,
        max_size_bytes=0,
        max_size_time=0,
        leaky=2,
    )
    front_worker = None
    front_elements: list[Gst.Element]
    if effective_front_blur is not None and effective_front_blur.enabled:
        # Масштабируем и обрезаем фронтальную камеру до размера оверлея до
        # размытия: Python-обработка получает маленький кадр, а не полный.
        # Ветка в углу работает на пониженном FPS, а композитор получает
        # кадры основной частоты через лёгкое дублирование videorate.
        capture_elements.extend(build_layout(analysis_fps))
        front_sink = make(
            "appsink",
            prefix + "front-blur-sink",
            emit_signals=False,
            max_buffers=2,
            drop=True,
            sync=False,
            caps=caps(
                f"video/x-raw,format=BGR,width={geometry.width},"
                f"height={geometry.height},framerate={analysis_fps}/1"
            ),
        )
        capture_elements.append(front_sink)
        front_appsrc = make(
            "appsrc",
            prefix + "front-blur-src",
            is_live=True,
            format=Gst.Format.TIME,
            do_timestamp=False,
            block=False,
            max_bytes=geometry.width * geometry.height * 3 * 2,
            caps=caps(
                f"video/x-raw,format=BGR,width={geometry.width},"
                f"height={geometry.height},framerate={analysis_fps}/1"
            ),
        )
        front_elements = [
            front_appsrc,
            make("videoconvert", prefix + "front-blur-convert"),
            make("videorate", prefix + "front-blur-rate"),
            make(
                "capsfilter",
                prefix + "front-alpha",
                caps=caps(
                    f"video/x-raw,format=BGRA,width={geometry.width},"
                    f"height={geometry.height},framerate={main_fps}/1"
                ),
            ),
        ]
        front_worker = BackgroundBlurWorker(
            front_sink,
            front_appsrc,
            geometry.width,
            geometry.height,
            analysis_fps,
            effective_front_blur,
        )
    else:
        front_elements = [
            *build_layout(main_fps),
            make("videoconvert", prefix + "front-alpha-convert"),
            make(
                "capsfilter",
                prefix + "front-alpha",
                caps=caps(
                    f"video/x-raw,format=BGRA,width={geometry.width},"
                    f"height={geometry.height},framerate={main_fps}/1"
                ),
            ),
        ]
    if overlay is not None:
        front_elements.append(overlay)
    front_elements.append(front_queue)

    elements: list[Gst.Element] = [
        main_queue,
        main_convert,
        compositor,
        *capture_elements,
        *front_elements,
        output_caps,
        output_tee,
    ]
    add_all(pipeline, elements)

    primary_pad = compositor.request_pad_simple("sink_0")
    front_pad = compositor.request_pad_simple("sink_1")
    if primary_pad is None or front_pad is None:
        raise PipelineError(_('Не удалось создать входы compositor для двух камер'))
    primary_pad.set_property("xpos", 0)
    primary_pad.set_property("ypos", 0)
    primary_pad.set_property("width", main_width)
    primary_pad.set_property("height", main_height)
    primary_pad.set_property("zorder", 0)
    front_pad.set_property("xpos", geometry.xpos)
    front_pad.set_property("ypos", geometry.ypos)
    front_pad.set_property("width", geometry.width)
    front_pad.set_property("height", geometry.height)
    front_pad.set_property("zorder", 1)

    # primary_tee -> queue -> convert -> compositor.sink_0
    for left_el, right_el in ((primary_tee, main_queue), (main_queue, main_convert)):
        if not left_el.link(right_el):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(left_el.get_name(), right_el.get_name())
            )
    if main_convert.get_static_pad("src").link(primary_pad) != Gst.PadLinkReturn.OK:
        raise PipelineError(_('Не удалось подключить основную камеру к compositor'))
    for left_el, right_el in zip(capture_elements, capture_elements[1:]):
        if not left_el.link(right_el):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(left_el.get_name(), right_el.get_name())
            )
    if front_worker is None:
        if not capture_elements[-1].link(front_elements[0]):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(
                    capture_elements[-1].get_name(), front_elements[0].get_name()
                )
            )
    for left_el, right_el in zip(front_elements, front_elements[1:]):
        if not left_el.link(right_el):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(left_el.get_name(), right_el.get_name())
            )
    if front_queue.get_static_pad("src").link(front_pad) != Gst.PadLinkReturn.OK:
        raise PipelineError(_('Не удалось подключить фронтальную камеру к compositor'))
    for left_el, right_el in (
        (compositor, output_caps),
        (output_caps, output_tee),
    ):
        if not left_el.link(right_el):
            raise PipelineError(
                _('Не удалось связать {} и {}').format(left_el.get_name(), right_el.get_name())
            )

    if overlay is not None:
        state = {"width": geometry.width, "height": geometry.height}

        def on_caps_changed(_element, current_caps):
            try:
                structure = current_caps.get_structure(0)
                width = int(structure.get_value("width"))
                height = int(structure.get_value("height"))
                if width > 0 and height > 0:
                    state["width"] = width
                    state["height"] = height
            except Exception as error:  # noqa: BLE001
                log.debug("маска: не удалось прочитать caps: %s", error)

        def on_draw(_element, cairo_context, _timestamp, _duration):
            try:
                _draw_mask(_element, cairo_context, state["width"], state["height"], mask)
            except Exception as error:  # noqa: BLE001 - маска не должна ронять поток
                log.debug("маска фронтальной камеры не нарисована: %s", error)

        overlay.connect("caps-changed", on_caps_changed)
        overlay.connect("draw", on_draw)

    return DualComposition(
        output_tee=output_tee,
        compositor=compositor,
        front_source=front_source,
        front_caps=front_caps,
        overlay=overlay,
        geometry=geometry,
        front_plan=front_plan,
        front_worker=front_worker,
        front_screen_capture=front_screen,
    )
