"""GTK-приложение Camera Recorder."""

from __future__ import annotations

import logging

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gst, Gtk  # noqa: E402

from . import APP_ID, APP_NAME
from .config import Config
from .i18n import set_language
from .ui.main_window import MainWindow

log = logging.getLogger(__name__)


class CameraRecorderApplication(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.window: MainWindow | None = None
        self.config: Config | None = None
        self.warning: str | None = None
        self.set_resource_base_path(None)

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        if not Gst.is_initialized():
            Gst.init(None)
        self.config, self.warning = Config.load()
        set_language(self.config.language)
        log.info("конфигурация: %s", Config.__module__)

    def do_activate(self) -> None:
        if self.window is None:
            assert self.config is not None
            self.window = MainWindow(self, self.config, self.warning)
        self.window.present()
