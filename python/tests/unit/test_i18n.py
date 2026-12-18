from __future__ import annotations

import ast
import gettext
import json
from pathlib import Path

import pytest

from camera_recorder import i18n
from camera_recorder.config import Config


@pytest.mark.parametrize(
    ("locale_value", "expected"),
    [
        ("ru_RU.UTF-8", "ru"),
        ("ru_RU", "ru"),
        ("ru", "ru"),
        ("en_US.UTF-8", "en"),
        ("en_GB.UTF-8", "en"),
        ("en", "en"),
        ("de_DE.UTF-8", "ru"),
        ("unknown_XX", "ru"),
    ],
)
def test_detect_language(locale_value, expected):
    assert i18n.detect_language(locale_value) == expected


def test_detect_language_from_python_locale(monkeypatch):
    monkeypatch.setattr(i18n, "_locale_from_system", lambda: ["en_US.UTF-8"])
    assert i18n.detect_language() == "en"
    monkeypatch.setattr(i18n, "_locale_from_system", lambda: ["de_DE.UTF-8"])
    assert i18n.detect_language() == "ru"


def test_set_language_auto_uses_locale_without_changing_environment(monkeypatch):
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    before = dict(i18n.os.environ)
    assert i18n.set_language("auto", locale_value="en_US.UTF-8") == "en"
    assert i18n.current_setting() == "auto"
    assert i18n.current_language() == "en"
    assert dict(i18n.os.environ) == before


def test_config_language_compatibility(tmp_path):
    path = tmp_path / "config.json"
    # Конфигурация 0.3.0 без language сохраняет остальные параметры.
    path.write_text(
        json.dumps(
            {
                "schema-version": 2,
                "camera": "cam-1",
                "profile": "high",
                "audio-enabled": True,
                "blur-enabled": True,
                "blur-strength": 77,
                "window-width": 640,
            }
        ),
        encoding="utf-8",
    )
    config, warning = Config.load(path)
    assert warning is None
    assert config.language == "auto"
    assert config.camera == "cam-1"
    assert config.profile == "high"
    assert config.audio_enabled is True
    assert config.blur_enabled is True and config.blur_strength == 77
    assert config.window_width == 640

    for value, expected in (("auto", "auto"), ("ru", "ru"), ("en", "en"), ("de", "auto")):
        config.language = value
        config.normalize()
        assert config.language == expected
        config.save(path)
        loaded, warning = Config.load(path)
        assert warning is None
        assert loaded.language == expected
        assert loaded.camera == "cam-1"
        assert loaded.profile == "high"
        assert loaded.audio_enabled is True
        assert loaded.blur_strength == 77


def test_gettext_ru_en_and_fallback(tmp_path):
    try:
        assert i18n.set_language("ru") == "ru"
        assert i18n._("Настройки") == "Настройки"
        assert i18n._("Начать запись") == "Начать запись"

        assert i18n.set_language("en") == "en"
        assert i18n._("Настройки") == "Settings"
        assert i18n._("Начать запись") == "Start recording"
        assert i18n._("Остановить запись") == "Stop recording"
        assert i18n._("Видеокодек") == "Video codec"
        assert i18n._("Аудиокодек") == "Audio codec"
        assert i18n._("Контейнер") == "Container"
        assert i18n._("Камера: {}").format("Cam") == "Camera: Cam"
        assert i18n._("Запись: {}").format("file.mp4") == "Recording: file.mp4"

        # Отсутствие каталога не ломает приложение и возвращает msgid.
        assert i18n.set_language("en", localedir=tmp_path) == "en"
        assert i18n._("Настройки") == "Настройки"
        assert i18n.translate_text("Настройки", "en", localedir=tmp_path) == "Настройки"
    finally:
        i18n.set_language("auto")


def test_gettext_plural_forms():
    try:
        assert i18n.set_language("en") == "en"
        assert i18n.ngettext("%d камера", "%d камер", 1) == "%d camera"
        assert i18n.ngettext("%d камера", "%d камер", 2) == "%d cameras"
        assert i18n.ngettext("%d камера", "%d камер", 5) == "%d cameras"

        assert i18n.set_language("ru") == "ru"
        assert i18n.ngettext("%d камера", "%d камер", 1) == "%d камера"
        assert i18n.ngettext("%d камера", "%d камер", 2) == "%d камеры"
        assert i18n.ngettext("%d камера", "%d камер", 5) == "%d камер"
    finally:
        i18n.set_language("auto")


def _source_msgids() -> list[str]:
    root = Path(__file__).resolve().parents[2] / "camera_recorder"
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts or path.name == "i18n.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "_"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                value = node.args[0].value
                if value and value not in found:
                    found.append(value)
    return found


def test_catalogs_cover_all_source_messages_and_locale_paths():
    msgids = _source_msgids()
    assert msgids
    assert i18n.LOCALE_DIR.is_dir()
    for language in ("ru", "en"):
        mo = i18n.LOCALE_DIR / language / "LC_MESSAGES" / "camera_recorder.mo"
        assert mo.is_file() and mo.stat().st_size > 0
        with mo.open("rb") as handle:
            catalog = gettext.GNUTranslations(handle)
        missing = [item for item in msgids if not catalog.gettext(item)]
        assert missing == [], (language, missing[:5])
        if language == "en":
            russian = [
                item
                for item in msgids
                if any("\u0400" <= char <= "\u04ff" for char in catalog.gettext(item))
            ]
            assert russian == [], russian[:5]


def test_english_translations_contain_no_russian_ui_text():
    try:
        assert i18n.set_language("en") == "en"
        for key in (
            "Камера",
            "Настройки",
            "Начать запись",
            "Остановить запись",
            "Микрофон",
            "Запись",
            "Профиль",
            "Разрешение",
            "Частота кадров",
            "Видеокодек",
            "Аудиокодек",
            "Контейнер",
            "Размытие фона",
            "Производительность",
            "Сбалансированное",
            "Высокое качество",
            "Язык интерфейса",
            "Изменить язык",
            "Не удалось получить список камер: {}",
        ):
            value = i18n._(key)
            assert value
            if key == "Изменить язык":
                # Строка динамического сообщения переводится отдельно.
                value = i18n._("Язык интерфейса будет применён после перезапуска приложения.")
            assert not any("\u0400" <= char <= "\u04ff" for char in value), (key, value)
    finally:
        i18n.set_language("auto")


def test_render_message_and_listeners_update_existing_texts():
    calls = []

    def listener():
        calls.append(i18n.current_language())

    previous = i18n.current_setting()
    i18n.register_listener(listener)
    try:
        i18n.set_language("ru")
        message = i18n._("Запись: {}").format("clip.mp4")
        assert message == "Запись: clip.mp4"
        assert i18n.render_message(message) == "Запись: clip.mp4"
        count = len(calls)
        i18n.set_language("en")
        assert len(calls) == count + 1 and calls[-1] == "en"
        assert i18n.render_message(message) == "Recording: clip.mp4"
        # Повторная установка того же языка не вызывает лишних обновлений.
        count = len(calls)
        i18n.set_language("en")
        assert len(calls) == count
        i18n.set_language("ru")
        assert i18n.render_message(message) == "Запись: clip.mp4"
    finally:
        i18n.unregister_listener(listener)
        i18n.set_language(previous)


def test_auto_effective_language_is_russian_in_english_catalog(monkeypatch):
    previous = i18n.current_setting()
    monkeypatch.setattr(i18n, "_locale_from_system", lambda: ["de_DE.UTF-8"])
    try:
        assert i18n.set_language("auto") == "ru"
        assert i18n.current_setting() == "auto"
        i18n.set_language("en")
        assert i18n._("Русский") == "Russian"
        assert i18n._("Фактический язык: {}").format(i18n._("Русский")) == (
            "Effective language: Russian"
        )
    finally:
        i18n.set_language(previous)
