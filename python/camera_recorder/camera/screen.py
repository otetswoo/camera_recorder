"""Захват экрана пользователя: X11 (ximagesrc) и Wayland (xdg-desktop-portal + PipeWire)."""

from __future__ import annotations
from ..i18n import _

import logging
import os
import uuid
from dataclasses import dataclass, field

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gio, Gst  # noqa: E402

from .device import CameraDevice
from .v4l2 import VideoMode

log = logging.getLogger(__name__)

SCREEN_SOURCE_ID = "screen"
PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SCREENCAST_IFACE = "org.freedesktop.portal.ScreenCast"
REQUEST_IFACE = "org.freedesktop.portal.Request"
SESSION_IFACE = "org.freedesktop.portal.Session"

# Значения битовой маски org.freedesktop.portal.ScreenCast.AvailableCursorModes.
CURSOR_MODE_HIDDEN = 1
CURSOR_MODE_EMBEDDED = 2
CURSOR_MODE_METADATA = 4


class ScreenCaptureError(RuntimeError):
    pass


@dataclass
class ScreenPortalSession:
    connection: Gio.DBusConnection | None = None
    handle: str | None = None
    node_id: int | None = None
    fd: int | None = None
    restore_token: str | None = None

    def close(self) -> None:
        connection = self.connection
        handle = self.handle
        fd = self.fd
        self.handle = None
        self.connection = None
        self.fd = None
        if connection is not None and handle:
            try:
                connection.call_sync(
                    PORTAL_BUS,
                    handle,
                    SESSION_IFACE,
                    "Close",
                    None,
                    None,
                    Gio.DBusCallFlags.NONE,
                    1500,
                    None,
                )
            except Exception as error:  # noqa: BLE001 - закрытие сессии не должно ронять приложение
                log.debug("не удалось закрыть сессию portal: %s", error)
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if connection is not None:
            try:
                connection.close_sync(None)
            except Exception:  # noqa: BLE001
                pass


@dataclass
class ScreenCapture:
    elements: list[Gst.Element]
    output: Gst.Element
    session: ScreenPortalSession | None = None
    backend: str = ""
    restore_token: str | None = None

    def close(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session = None


def _has_element(name: str) -> bool:
    if not Gst.is_initialized():
        Gst.init(None)
    return Gst.ElementFactory.find(name) is not None


def _portal_available() -> bool:
    if not _has_element("pipewiresrc"):
        return False
    try:
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = connection.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "NameHasOwner",
            GLib.Variant("(s)", (PORTAL_BUS,)),
            GLib.VariantType.new("(b)"),
            Gio.DBusCallFlags.NONE,
            700,
            None,
        )
        return bool(reply.unpack()[0])
    except Exception as error:  # noqa: BLE001
        log.debug("portal недоступен: %s", error)
        return False


def _is_wayland_session() -> bool:
    session_type = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    return bool(os.environ.get("WAYLAND_DISPLAY")) or session_type == "wayland"


def screen_capture_backend() -> str | None:
    """Возвращает backend захвата экрана или None, если он недоступен.

    Wayland (GNOME, KDE Plasma и др.) — xdg-desktop-portal ScreenCast + pipewiresrc.
    X11 (XFCE4, KDE, GNOME) — ximagesrc. Для Wayland-сессии с XWayland допускается
    резервный x11-захват, если portal недоступен.
    """
    if _is_wayland_session() and _portal_available():
        return "portal"
    if os.environ.get("DISPLAY") and _has_element("ximagesrc"):
        return "x11"
    return None


def screen_source() -> CameraDevice | None:
    backend = screen_capture_backend()
    if backend is None:
        return None
    modes = (
        VideoMode(1280, 720, 25, False, "YUYV"),
        VideoMode(640, 360, 12, False, "YUYV"),
        VideoMode(1920, 1080, 30, False, "YUYV"),
    )
    return CameraDevice(
        id=SCREEN_SOURCE_ID,
        name=_('Трансляция экрана'),
        path="",
        driver=backend,
        modes=modes,
        kind="screen",
    )


def _unwrap(value):
    if isinstance(value, GLib.Variant):
        return value.unpack()
    return value


def _predict_request_path(connection: Gio.DBusConnection, token: str) -> str:
    unique = connection.get_unique_name() or ""
    sender = unique.lstrip(":").replace(".", "_")
    return f"{PORTAL_PATH}/request/{sender}/{token}"


def _portal_version(connection) -> int:
    try:
        reply = connection.call_sync(
            PORTAL_BUS,
            PORTAL_PATH,
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", (SCREENCAST_IFACE, "version")),
            GLib.VariantType.new("(v)"),
            Gio.DBusCallFlags.NONE,
            2000,
            None,
        )
        value = _unwrap(reply)[0]
        return int(_unwrap(value))
    except Exception as error:  # noqa: BLE001
        log.debug("не удалось определить версию ScreenCast portal: %s", error)
        return 0


def _available_cursor_modes(connection) -> int:
    """Возвращает битовую маску поддерживаемых portal режимов курсора."""
    try:
        reply = connection.call_sync(
            PORTAL_BUS,
            PORTAL_PATH,
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", (SCREENCAST_IFACE, "AvailableCursorModes")),
            GLib.VariantType.new("(v)"),
            Gio.DBusCallFlags.NONE,
            2000,
            None,
        )
        value = _unwrap(reply)
        if isinstance(value, tuple) and value:
            value = value[0]
        return int(_unwrap(value))
    except Exception as error:  # noqa: BLE001
        log.debug("не удалось получить AvailableCursorModes: %s", error)
        return 0


def _select_cursor_mode(available_modes: int) -> int | None:
    """Выбирает режим курсора или None, чтобы использовать режим portal по умолчанию.

    По интерфейсу ScreenCast значения cursor_mode — битовая маска:
    1 — скрытый курсор, 2 — встроенный в кадр, 4 — метаданные.
    Если backend не сообщает режимы (например, после сбоя portal-gnome),
    параметр лучше не передавать: тогда portal применит скрытый режим сам.
    """
    if available_modes & CURSOR_MODE_EMBEDDED:
        return CURSOR_MODE_EMBEDDED
    if available_modes & CURSOR_MODE_HIDDEN:
        return CURSOR_MODE_HIDDEN
    return None


def _open_pipewire_remote(connection, session_handle: str) -> int:
    """Открывает PipeWire remote через portal и возвращает dup файлового дескриптора."""
    try:
        reply, fd_list = connection.call_with_unix_fd_list_sync(
            PORTAL_BUS,
            PORTAL_PATH,
            SCREENCAST_IFACE,
            "OpenPipeWireRemote",
            GLib.Variant("(oa{sv})", (session_handle, {})),
            GLib.VariantType.new("(h)"),
            Gio.DBusCallFlags.NONE,
            8000,
            None,
            None,
        )
        index = int(_unwrap(reply)[0])
        raw_fd = fd_list.get(index)
        if raw_fd is None or int(raw_fd) < 0:
            raise OSError("portal вернул некорректный PipeWire fd")
        return os.dup(int(raw_fd))
    except Exception as error:  # noqa: BLE001
        raise ScreenCaptureError(
            _('Не удалось открыть PipeWire-поток экрана: {}').format(error)
        ) from error


def _portal_request(
    connection,
    context,
    interface,
    method,
    build_parameters,
    timeout: float = 180.0,
    cancel_event=None,
):
    """Вызывает метод portal, возвращающий Request, и ждёт сигнал Response."""
    if cancel_event is not None and cancel_event.is_set():
        raise ScreenCaptureError(_('Захват экрана отменён пользователем'))
    token = "camera_recorder_" + uuid.uuid4().hex
    predicted = _predict_request_path(connection, token)
    loop = GLib.MainLoop.new(context, False)
    state: dict = {}
    subscribed_path = {"value": predicted}

    def on_response(_conn, _sender, object_path, _iface, _signal, parameters):
        try:
            code, results = parameters.unpack()
        except Exception as error:  # noqa: BLE001
            state["error"] = error
            loop.quit()
            return
        state["code"] = int(code)
        state["results"] = results or {}
        loop.quit()

    subscription = connection.signal_subscribe(
        PORTAL_BUS,
        REQUEST_IFACE,
        "Response",
        predicted,
        None,
        Gio.DBusSignalFlags.NONE,
        on_response,
    )
    timeout_source = GLib.timeout_source_new_seconds(int(timeout))
    timeout_source.set_callback(
        lambda *_args: (state.__setitem__("timeout", True), loop.quit(), False)[-1]
    )
    timeout_source.attach(context)
    cancel_source = None
    if cancel_event is not None:
        cancel_source = GLib.timeout_source_new(200)

        def on_cancel_tick(*_args):
            if cancel_event.is_set():
                state["cancelled"] = True
                try:
                    connection.call_sync(
                        PORTAL_BUS,
                        subscribed_path["value"],
                        REQUEST_IFACE,
                        "Close",
                        None,
                        None,
                        Gio.DBusCallFlags.NONE,
                        1000,
                        None,
                    )
                except Exception:  # noqa: BLE001
                    pass
                loop.quit()
                return False
            return True

        cancel_source.set_callback(on_cancel_tick)
        cancel_source.attach(context)
    try:
        reply = connection.call_sync(
            PORTAL_BUS,
            PORTAL_PATH,
            interface,
            method,
            build_parameters(token),
            GLib.VariantType.new("(o)"),
            Gio.DBusCallFlags.NONE,
            8000,
            None,
        )
        request_path = _unwrap(reply)[0]
        if request_path != subscribed_path["value"]:
            connection.signal_unsubscribe(subscription)
            subscribed_path["value"] = request_path
            subscription = connection.signal_subscribe(
                PORTAL_BUS,
                REQUEST_IFACE,
                "Response",
                request_path,
                None,
                Gio.DBusSignalFlags.NONE,
                on_response,
            )
        loop.run()
    finally:
        try:
            connection.signal_unsubscribe(subscription)
        except Exception:  # noqa: BLE001
            pass
        try:
            timeout_source.destroy()
        except Exception:  # noqa: BLE001
            pass
        if cancel_source is not None:
            try:
                cancel_source.destroy()
            except Exception:  # noqa: BLE001
                pass
    if state.get("error") is not None:
        raise ScreenCaptureError(_('Ошибка portal захвата экрана: {}').format(state["error"]))
    if state.get("timeout"):
        raise ScreenCaptureError(_('Истекло время ожидания разрешения на захват экрана'))
    if state.get("cancelled"):
        raise ScreenCaptureError(_('Захват экрана отменён пользователем'))
    code = state.get("code", 2)
    if code == 1:
        raise ScreenCaptureError(_('Захват экрана отменён пользователем'))
    if code != 0:
        raise ScreenCaptureError(_('Portal не разрешил захват экрана (код {})').format(code))
    return state.get("results") or {}


def _portal_start(
    restore_token: str | None = None,
    cancel_event=None,
) -> ScreenPortalSession:
    """Открывает сессию ScreenCast и возвращает PipeWire node_id и fd для pipewiresrc."""
    context = GLib.MainContext.new()
    context.push_thread_default()
    connection = None
    session_handle = None
    remote_fd = None
    try:
        address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
        connection = Gio.DBusConnection.new_for_address_sync(
            address,
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None,
            None,
        )
        version = _portal_version(connection)
        session_token = "camera_recorder_session_" + uuid.uuid4().hex

        def create_params(token):
            return GLib.Variant(
                "(a{sv})",
                (
                    {
                        "handle_token": GLib.Variant("s", token),
                        "session_handle_token": GLib.Variant("s", session_token),
                    },
                ),
            )

        created = _portal_request(
            connection,
            context,
            SCREENCAST_IFACE,
            "CreateSession",
            create_params,
            cancel_event=cancel_event,
        )
        session_handle = _unwrap(created.get("session_handle"))
        if not session_handle:
            raise ScreenCaptureError(_('Portal не вернул идентификатор сессии захвата экрана'))

        available_cursor_modes = (
            _available_cursor_modes(connection) if version >= 2 else 0
        )
        cursor_mode = _select_cursor_mode(available_cursor_modes)
        if version >= 2:
            log.info(
                "portal ScreenCast: AvailableCursorModes=%s, выбран cursor_mode=%s",
                available_cursor_modes,
                cursor_mode,
            )

        def select_params(token):
            options = {
                "handle_token": GLib.Variant("s", token),
                "types": GLib.Variant("u", 1),  # MONITOR
                "multiple": GLib.Variant("b", False),
            }
            if cursor_mode is not None:
                options["cursor_mode"] = GLib.Variant("u", cursor_mode)
            if version >= 4:
                options["persist_mode"] = GLib.Variant("u", 2)
                if restore_token:
                    options["restore_token"] = GLib.Variant("s", restore_token)
            return GLib.Variant("(oa{sv})", (session_handle, options))

        _portal_request(
            connection,
            context,
            SCREENCAST_IFACE,
            "SelectSources",
            select_params,
            cancel_event=cancel_event,
        )

        def start_params(token):
            return GLib.Variant(
                "(osa{sv})",
                (
                    session_handle,
                    "",
                    {"handle_token": GLib.Variant("s", token)},
                ),
            )

        started = _portal_request(
            connection,
            context,
            SCREENCAST_IFACE,
            "Start",
            start_params,
            cancel_event=cancel_event,
        )
        if cancel_event is not None and cancel_event.is_set():
            raise ScreenCaptureError(_('Захват экрана отменён пользователем'))
        streams = _unwrap(started.get("streams")) or []
        if not streams:
            raise ScreenCaptureError(_('Portal не вернул поток экрана'))
        first = streams[0]
        node_id = int(_unwrap(first[0]))
        new_token = _unwrap(started.get("restore_token"))
        if new_token is not None:
            new_token = str(new_token) or None
        remote_fd = _open_pipewire_remote(connection, session_handle)
        if cancel_event is not None and cancel_event.is_set():
            raise ScreenCaptureError(_('Захват экрана отменён пользователем'))
        log.info("portal ScreenCast: node_id=%s, fd=%s", node_id, remote_fd)
        session = ScreenPortalSession(
            connection=connection,
            handle=session_handle,
            node_id=node_id,
            fd=remote_fd,
            restore_token=new_token,
        )
        connection = None
        remote_fd = None
        return session
    except Exception:
        if connection is not None and session_handle:
            try:
                connection.call_sync(
                    PORTAL_BUS,
                    session_handle,
                    SESSION_IFACE,
                    "Close",
                    None,
                    None,
                    Gio.DBusCallFlags.NONE,
                    1500,
                    None,
                )
            except Exception:  # noqa: BLE001
                pass
        if remote_fd is not None:
            try:
                os.close(remote_fd)
            except OSError:
                pass
        raise
    finally:
        if connection is not None:
            try:
                connection.close_sync(None)
            except Exception:  # noqa: BLE001
                pass
        context.pop_thread_default()


def _make(factory: str, name: str | None = None, **properties) -> Gst.Element:
    if not Gst.is_initialized():
        Gst.init(None)
    element = Gst.ElementFactory.make(factory, name)
    if element is None:
        raise ScreenCaptureError(_('Не найден элемент GStreamer «{}»').format(factory))
    for key, value in properties.items():
        element.set_property(key.replace("_", "-"), value)
    return element


def create_screen_capture(
    plan,
    *,
    prefix: str = "screen-",
    name_prefix: str = "screen",
    test_pattern: bool = False,
    restore_token: str | None = None,
    cancel_event=None,
) -> ScreenCapture:
    """Собирает цепочку захвата экрана, приведённую к размеру и FPS плана."""
    if not Gst.is_initialized():
        Gst.init(None)
    backend = "test" if test_pattern else screen_capture_backend()
    if backend is None:
        raise ScreenCaptureError(
            _('Захват экрана недоступен: нет ximagesrc/X11 или portal/PipeWire на Wayland')
        )
    session: ScreenPortalSession | None = None
    if backend == "portal":
        session = _portal_start(restore_token=restore_token, cancel_event=cancel_event)
        source = _make(
            "pipewiresrc",
            name_prefix + "-source",
            fd=int(session.fd),
            path=str(session.node_id),
            do_timestamp=True,
            always_copy=True,
        )
    elif backend == "x11":
        source = _make(
            "ximagesrc",
            name_prefix + "-source",
            use_damage=False,
            show_pointer=True,
        )
    else:
        source = _make("videotestsrc", name_prefix + "-source", is_live=True, pattern="smpte")
    elements: list[Gst.Element] = [source, _make("videoconvert", prefix + "convert")]
    try:
        elements.extend(
            [
                _make("videoscale", prefix + "scale"),
                _make("videorate", prefix + "rate"),
                _make(
                    "capsfilter",
                    prefix + "size",
                    caps=Gst.Caps.from_string(
                        f"video/x-raw,width={int(plan.width)},height={int(plan.height)},"
                        f"framerate={max(1, int(plan.target_fps))}/1"
                    ),
                ),
            ]
        )
        # Связывание выполняет вызывающий pipeline после add_all(): так
        # элементы попадают в один граф до проверки совместимости caps.
    except Exception:
        if session is not None:
            session.close()
        raise
    return ScreenCapture(
        elements=elements,
        output=elements[-1],
        session=session,
        backend=backend,
        restore_token=session.restore_token if session is not None else None,
    )
