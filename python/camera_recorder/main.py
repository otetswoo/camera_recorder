"""Точка входа Camera Recorder."""

from __future__ import annotations
from .i18n import _, set_language

import argparse
import sys
from pathlib import Path

from . import APP_ID, APP_NAME, __version__
from .compat import DependencyError, require_gui_dependencies
from .logging_setup import setup_logging
from .utils.paths import ensure_vendor_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="camera-recorder", description=APP_NAME)
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument("--diagnostics", action="store_true", help=_('отчёт об окружении и устройствах'))
    parser.add_argument("--verify-encoders", action="store_true", help=_('проверить кодировщики тестовым запуском'))
    parser.add_argument("--list-devices", action="store_true", help=_('краткий список камер и микрофонов'))
    parser.add_argument("--self-test", action="store_true", help=_('записать тестовый файл без интерфейса'))
    parser.add_argument("--gui-selftest", action="store_true", help=_('проверить окно и минималистичный режим'))
    parser.add_argument("--seconds", type=int, default=5, help=_('длительность self-test, секунды'))
    parser.add_argument("--test-source", action="store_true", help=_('использовать videotestsrc вместо камеры'))
    parser.add_argument("--with-audio", action="store_true", help=_('записывать звук в self-test и GUI-проверке'))
    parser.add_argument("--output-dir", type=Path, default=None, help=_('каталог для self-test'))
    parser.add_argument(
        "--reset-config",
        action="store_true",
        help=_('сбросить пользовательские настройки к значениям по умолчанию (файл будет перезаписан)'),
    )
    parser.add_argument("--debug", action="store_true", help=_('подробный журнал'))
    return parser


def main(argv: list[str] | None = None) -> int:
    ensure_vendor_path()
    from .config import Config
    preloaded, _config_warning = Config.load()
    set_language(preloaded.language)
    arguments = build_parser().parse_args(argv)
    setup_logging(debug=arguments.debug, console=True)

    if arguments.reset_config:
        from .config import Config
        from .utils.paths import config_path

        target = config_path()
        Config.reset(target)
        print(_('Настройки сброшены: {}').format(target))
        return 0

    if arguments.diagnostics or arguments.list_devices or arguments.self_test:
        from . import diagnostics

        if arguments.diagnostics:
            return diagnostics.run_diagnostics(verify_encoders=arguments.verify_encoders)
        if arguments.list_devices:
            return diagnostics.list_devices()
        return diagnostics.self_test(
            seconds=max(1, arguments.seconds),
            test_source=arguments.test_source,
            output_dir=arguments.output_dir,
            audio=arguments.with_audio,
        )

    try:
        require_gui_dependencies()
    except DependencyError as error:
        print(_('Camera Recorder не может запустить интерфейс.'), file=sys.stderr)
        print(str(error), file=sys.stderr)
        print(
            _('Проверьте окружение без запуска GUI: python3 -m camera_recorder --diagnostics'),
            file=sys.stderr,
        )
        return 1

    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gst", "1.0")
    from gi.repository import GLib, Gtk

    from .application import CameraRecorderApplication

    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)
    Gtk.Window.set_default_icon_name(APP_ID)

    if arguments.gui_selftest:
        from .ui.selftest import run_gui_selftest

        return run_gui_selftest(arguments)

    application = CameraRecorderApplication()
    return application.run([sys.argv[0]])


if __name__ == "__main__":
    raise SystemExit(main())
