"""Системный трей через StatusNotifierItem (D-Bus) без внешних зависимостей."""

from __future__ import annotations
from ..i18n import _

import logging
import os
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .. import APP_NAME  # noqa: E402

log = logging.getLogger(__name__)

SNI_IFACE = "org.kde.StatusNotifierItem"
MENU_IFACE = "com.canonical.dbusmenu"
WATCHER_NAME = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"
TRAY_ICON_DIR = Path(__file__).resolve().parent.parent / "icons"
INTERFACE_SCHEMA = "org.gnome.desktop.interface"

_SNI_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <signal name="NewIcon"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
    <signal name="NewTitle"/>
  </interface>
</node>
"""

_MENU_XML = """
<node>
  <interface name="com.canonical.dbusmenu">
    <method name="GetLayout">
      <arg name="parentId" type="i" direction="in"/>
      <arg name="recursionDepth" type="i" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="revision" type="u" direction="out"/>
      <arg name="layout" type="(ia{sv}av)" direction="out"/>
    </method>
    <method name="GetGroupProperties">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="propertyNames" type="as" direction="in"/>
      <arg name="properties" type="a(ia{sv})" direction="out"/>
    </method>
    <method name="GetProperty">
      <arg name="id" type="i" direction="in"/>
      <arg name="name" type="s" direction="in"/>
      <arg name="value" type="v" direction="out"/>
    </method>
    <method name="Event">
      <arg name="id" type="i" direction="in"/>
      <arg name="eventId" type="s" direction="in"/>
      <arg name="data" type="v" direction="in"/>
      <arg name="timestamp" type="u" direction="in"/>
    </method>
    <method name="EventGroup">
      <arg name="events" type="a(isvu)" direction="in"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <method name="AboutToShow">
      <arg name="id" type="i" direction="in"/>
      <arg name="needUpdate" type="b" direction="out"/>
    </method>
    <method name="AboutToShowGroup">
      <arg name="ids" type="ai" direction="in"/>
      <arg name="updatesNeeded" type="ai" direction="out"/>
      <arg name="idErrors" type="ai" direction="out"/>
    </method>
    <signal name="LayoutUpdated">
      <arg name="revision" type="u"/>
      <arg name="parent" type="i"/>
    </signal>
    <signal name="ItemsPropertiesUpdated">
      <arg name="updatedProps" type="a(ia{sv})"/>
      <arg name="removedProps" type="a(ias)"/>
    </signal>
  </interface>
</node>
"""


def tray_theme_variant(color_scheme: str, gtk_theme: str = "") -> str:
    """Возвращает вариант иконки трея: light для светлой панели, dark для тёмной."""
    scheme = (color_scheme or "").strip().lower()
    theme = (gtk_theme or "").strip().lower()
    if scheme == "prefer-light":
        return "light"
    if scheme == "prefer-dark":
        return "dark"
    if any(marker in theme for marker in ("dark", "black")):
        return "dark"
    if "light" in theme:
        return "light"
    return "dark"


def tray_icon_path(
    recording: bool, variant: str, icon_dir: Path | None = None
) -> Path | None:
    directory = icon_dir or TRAY_ICON_DIR
    state = "-recording" if recording else ""
    path = directory / f"camera-recorder-tray{state}-{variant}.svg"
    return path if path.is_file() else None


def tray_icon_name(
    recording: bool, variant: str, icon_dir: Path | None = None
) -> str:
    path = tray_icon_path(recording, variant, icon_dir)
    if path is not None:
        return str(path)
    return "media-record-symbolic" if recording else "camera-web-symbolic"


def _void() -> GLib.Variant:
    return GLib.Variant("()", ())


class SystemTray:
    """Минимальный StatusNotifierItem с меню «Показать / Запись / Выход»."""

    def __init__(self, on_show, on_toggle, on_quit) -> None:
        self.on_show = on_show
        self.on_toggle = on_toggle
        self.on_quit = on_quit
        self.available = False
        self.recording = False
        self._connection: Gio.DBusConnection | None = None
        self._service_name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self._revision = 1
        self._registrations: list[int] = []
        self._theme_settings: Gio.Settings | None = None
        self._theme_handlers: list[int] = []
        self._variant = self._read_theme_variant()
        self._init_theme_listener()
        self._start()

    # ------------------------------------------------------------------ theme
    @staticmethod
    def _settings_variant(settings: Gio.Settings) -> str:
        try:
            color_scheme = settings.get_string("color-scheme")
        except Exception:  # noqa: BLE001 - ключ есть не во всех версиях GSettings
            color_scheme = ""
        try:
            gtk_theme = settings.get_string("gtk-theme")
        except Exception:  # noqa: BLE001
            gtk_theme = ""
        return tray_theme_variant(color_scheme, gtk_theme)

    def _read_theme_variant(self) -> str:
        try:
            source = Gio.SettingsSchemaSource.get_default()
            if source is None or source.lookup(INTERFACE_SCHEMA, True) is None:
                return "dark"
            settings = Gio.Settings.new(INTERFACE_SCHEMA)
            return self._settings_variant(settings)
        except Exception:  # noqa: BLE001 - трей не должен ломать запуск
            return "dark"

    def _init_theme_listener(self) -> None:
        try:
            source = Gio.SettingsSchemaSource.get_default()
            if source is None or source.lookup(INTERFACE_SCHEMA, True) is None:
                return
            settings = Gio.Settings.new(INTERFACE_SCHEMA)
            self._theme_settings = settings
            self._theme_handlers = [
                settings.connect("changed::color-scheme", self._on_theme_changed),
                settings.connect("changed::gtk-theme", self._on_theme_changed),
            ]
        except Exception:  # noqa: BLE001
            self._theme_settings = None
            self._theme_handlers = []

    def _on_theme_changed(self, settings: Gio.Settings, _key: str) -> None:
        variant = self._settings_variant(settings)
        if variant == self._variant:
            return
        self._variant = variant
        log.debug("тема трея изменилась: %s", variant)
        self._emit_icon_changed()

    def icon_name(self) -> str:
        return tray_icon_name(self.recording, self._variant)

    def icon_theme_path(self) -> str:
        return str(TRAY_ICON_DIR) if TRAY_ICON_DIR.is_dir() else ""

    def _start(self) -> None:
        try:
            address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
            connection = Gio.DBusConnection.new_for_address_sync(
                address,
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
                | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None,
                None,
            )
            if connection is None:
                return
            reply = connection.call_sync(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "NameHasOwner",
                GLib.Variant("(s)", (WATCHER_NAME,)),
                GLib.VariantType.new("(b)"),
                Gio.DBusCallFlags.NONE,
                1000,
                None,
            )
            if not reply.unpack()[0]:
                log.debug("StatusNotifierWatcher недоступен — трей отключён")
                return
            self._connection = connection
            Gio.bus_own_name_on_connection(
                connection,
                self._service_name,
                Gio.BusNameOwnerFlags.NONE,
                None,
                None,
            )
            sns_node = Gio.DBusNodeInfo.new_for_xml(_SNI_XML)
            menu_node = Gio.DBusNodeInfo.new_for_xml(_MENU_XML)
            sni_iface = sns_node.interfaces[0]
            menu_iface = menu_node.interfaces[0]
            sni_registration = connection.register_object(
                ITEM_PATH,
                sni_iface,
                self._on_sni_method,
                self._on_sni_property,
                None,
            )
            menu_registration = connection.register_object(
                MENU_PATH,
                menu_iface,
                self._on_menu_method,
                self._on_menu_property,
                None,
            )
            self._registrations = [sni_registration, menu_registration]
            connection.call_sync(
                WATCHER_NAME,
                WATCHER_PATH,
                WATCHER_NAME,
                "RegisterStatusNotifierItem",
                GLib.Variant("(s)", (self._service_name,)),
                None,
                Gio.DBusCallFlags.NONE,
                2000,
                None,
            )
            self.available = True
            log.info("трей StatusNotifierItem зарегистрирован")
        except Exception as error:  # noqa: BLE001 - трей не должен ломать приложение
            log.debug("не удалось подключить трей: %s", error)
            self._connection = None
            self._registrations = []
            self.available = False

    # ------------------------------------------------------------------ state
    def set_recording(self, recording: bool) -> None:
        recording = bool(recording)
        if recording == self.recording:
            return
        self.recording = recording
        self._emit_icon_changed()
        self._emit_menu_changed()

    def _emit_icon_changed(self) -> None:
        if not self.available or self._connection is None:
            return
        try:
            self._connection.emit_signal(
                None, ITEM_PATH, SNI_IFACE, "NewIcon", None
            )
            self._connection.emit_signal(
                None,
                ITEM_PATH,
                SNI_IFACE,
                "NewStatus",
                GLib.Variant("(s)", ("Active",)),
            )
            self._connection.emit_signal(None, ITEM_PATH, SNI_IFACE, "NewTitle", None)
        except Exception:  # noqa: BLE001
            pass

    def _emit_menu_changed(self) -> None:
        if not self.available or self._connection is None:
            return
        self._revision += 1
        try:
            self._connection.emit_signal(
                None,
                MENU_PATH,
                MENU_IFACE,
                "LayoutUpdated",
                GLib.Variant("(ui)", (self._revision, 0)),
            )
        except Exception:  # noqa: BLE001
            pass

    def _dispatch_menu(self, item_id: int) -> None:
        callback = {1: self.on_show, 2: self.on_toggle, 3: self.on_quit}.get(int(item_id))
        if callback is None:
            return
        GLib.idle_add(lambda: (callback(), False)[1])

    # ------------------------------------------------------------------- SNI
    def _on_sni_method(
        self, _conn, _sender, _path, _iface, method, _params, invocation
    ) -> None:
        try:
            if method == "Activate":
                GLib.idle_add(lambda: (self.on_show(), False)[1])
            elif method == "SecondaryActivate":
                GLib.idle_add(lambda: (self.on_toggle(), False)[1])
            invocation.return_value(_void())
        except Exception:  # noqa: BLE001
            invocation.return_value(_void())

    def _on_sni_property(
        self, _conn, _sender, _path, _iface, prop
    ) -> GLib.Variant:
        values = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "camera-recorder"),
            "Title": GLib.Variant("s", str(APP_NAME)),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", self.icon_name()),
            "IconThemePath": GLib.Variant("s", self.icon_theme_path()),
            "OverlayIconName": GLib.Variant("s", ""),
            "AttentionIconName": GLib.Variant("s", ""),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
        }
        return values.get(prop, GLib.Variant("s", ""))

    def _on_menu_property(
        self, _conn, _sender, _path, _iface, prop
    ) -> GLib.Variant:
        if prop == "Version":
            return GLib.Variant("u", 3)
        if prop == "TextDirection":
            return GLib.Variant("s", "ltr")
        if prop == "Status":
            return GLib.Variant("s", "normal")
        if prop == "IconThemePath":
            return GLib.Variant("as", [])
        return GLib.Variant("s", "")

    # ------------------------------------------------------------------ menu
    def _menu_items(self) -> dict[int, str]:
        return {
            1: _('Показать окно'),
            2: _('Остановить запись') if self.recording else _('Начать запись'),
            3: _('Выход'),
        }

    def _item_props(self, item_id: int) -> dict[str, GLib.Variant]:
        items = self._menu_items()
        if item_id == 0:
            return {"children-display": GLib.Variant("s", "submenu")}
        if item_id not in items:
            return {}
        return {
            "label": GLib.Variant("s", items[item_id]),
            "enabled": GLib.Variant("b", True),
            "visible": GLib.Variant("b", True),
        }

    def _build_layout(self, parent_id: int = 0):
        props = self._item_props(parent_id)
        children = []
        if int(parent_id) == 0:
            for item_id in (1, 2, 3):
                child = (item_id, self._item_props(item_id), [])
                children.append(GLib.Variant("(ia{sv}av)", child))
        return (int(parent_id), props, children)

    def _on_menu_method(
        self, _conn, _sender, _path, _iface, method, params, invocation
    ) -> None:
        try:
            if method == "GetLayout":
                args = params.unpack()
                parent_id = int(args[0]) if args else 0
                layout = self._build_layout(parent_id)
                invocation.return_value(
                    GLib.Variant("(u(ia{sv}av))", (self._revision, layout))
                )
                return
            if method == "GetGroupProperties":
                ids = params.unpack()[0]
                rows = [(int(item_id), self._item_props(int(item_id))) for item_id in ids]
                invocation.return_value(GLib.Variant("(a(ia{sv}))", (rows,)))
                return
            if method == "GetProperty":
                item_id, name = params.unpack()
                value = self._item_props(int(item_id)).get(
                    str(name), GLib.Variant("s", "")
                )
                invocation.return_value(GLib.Variant("(v)", (value,)))
                return
            if method == "Event":
                item_id, event_id, _data, _timestamp = params.unpack()
                if str(event_id) == "clicked":
                    self._dispatch_menu(int(item_id))
                invocation.return_value(_void())
                return
            if method == "EventGroup":
                events = params.unpack()[0]
                for item_id, event_id, _data, _timestamp in events:
                    if str(event_id) == "clicked":
                        self._dispatch_menu(int(item_id))
                invocation.return_value(GLib.Variant("(ai)", ([],)))
                return
            if method == "AboutToShow":
                invocation.return_value(GLib.Variant("(b)", (False,)))
                return
            if method == "AboutToShowGroup":
                ids = params.unpack()[0]
                invocation.return_value(
                    GLib.Variant("(aiai)", ([], [int(item_id) for item_id in ids]))
                )
                return
            invocation.return_value(_void())
        except Exception as error:  # noqa: BLE001 - ошибка меню не должна ронять трей
            log.debug("ошибка dbusmenu.%s: %s", method, error)
            try:
                invocation.return_value(_void())
            except Exception:  # noqa: BLE001
                pass

    def close(self) -> None:
        settings = self._theme_settings
        handlers = self._theme_handlers
        self._theme_settings = None
        self._theme_handlers = []
        if settings is not None:
            for handler in handlers:
                try:
                    settings.disconnect(handler)
                except Exception:  # noqa: BLE001
                    pass
        connection = self._connection
        registrations = self._registrations
        self._connection = None
        self._registrations = []
        self.available = False
        if connection is None:
            return
        for registration_id in registrations:
            try:
                connection.unregister_object(registration_id)
            except Exception:  # noqa: BLE001
                pass
        try:
            connection.close_sync(None)
        except Exception:  # noqa: BLE001
            pass
