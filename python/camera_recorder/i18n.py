"""Локализация Camera Recorder через GNU gettext.

Исходные строки интерфейса написаны на русском языке и одновременно являются
msgid каталогов. Русский каталог возвращает их без изменений, английский
содержит переводы. Выбор языка хранится в Config.language как auto/ru/en.
"""

from __future__ import annotations

import gettext
import locale
import os
from pathlib import Path

DOMAIN = "camera_recorder"
LANGUAGE_AUTO = "auto"
LANGUAGE_RU = "ru"
LANGUAGE_EN = "en"
LANGUAGES = (LANGUAGE_AUTO, LANGUAGE_RU, LANGUAGE_EN)
SUPPORTED_LANGUAGES = (LANGUAGE_RU, LANGUAGE_EN)
LOCALE_DIR = Path(__file__).resolve().parent / "locale"

_state = {
    "setting": LANGUAGE_AUTO,
    "language": LANGUAGE_RU,
    "translation": gettext.NullTranslations(),
}
_listeners: list = []


class TranslatedText(str):
    """Строка с сохранённым msgid и аргументами для повторного перевода."""

    def __new__(cls, value, msgid=None, args=(), kwargs=None):
        obj = super().__new__(cls, value)
        obj.msgid = msgid
        obj.args = tuple(args)
        obj.kwargs = dict(kwargs or {})
        return obj

    def format(self, *args, **kwargs):
        rendered = str(self).format(*args, **kwargs)
        return TranslatedText(rendered, getattr(self, "msgid", None), args, kwargs)


def normalize_language(value: str | None) -> str:
    """Приводит значение настройки к допустимому auto/ru/en."""
    key = str(value or "").strip().lower()
    if key in LANGUAGES:
        return key
    return LANGUAGE_AUTO


def _normalize_locale(value: str | None) -> str:
    if not value:
        return ""
    text = str(value).strip().lower().replace("-", "_")
    if "." in text:
        text = text.split(".", 1)[0]
    if "@" in text:
        text = text.split("@", 1)[0]
    return text


def _locale_from_system() -> list[str]:
    candidates: list[str] = []
    for category in (getattr(locale, "LC_MESSAGES", None), locale.LC_CTYPE):
        if category is None:
            continue
        try:
            language, encoding = locale.getlocale(category)
        except Exception:  # noqa: BLE001 - локаль может быть некорректной
            language = None
        if language:
            candidates.append(f"{language}.{encoding}" if encoding else language)
    try:
        language, encoding = locale.getlocale()
    except Exception:  # noqa: BLE001
        language = None
    if language:
        candidates.append(f"{language}.{encoding}" if encoding else language)
    # Переменные окружения — только резерв после штатных функций locale.
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(name)
        if value:
            candidates.append(value)
    return candidates


def detect_language(locale_value: str | None = None) -> str:
    """Определяет язык по системной локали, не меняя её и окружение.

    en_US/en_GB/en -> en; ru_RU/ru -> ru; de_DE, C/POSIX, неизвестные -> ru.
    """
    if locale_value is not None:
        candidates = [locale_value]
    else:
        candidates = _locale_from_system()
    for candidate in candidates:
        normalized = _normalize_locale(candidate)
        if not normalized or normalized in ("c", "posix"):
            continue
        if normalized == "en" or normalized.startswith("en_"):
            return LANGUAGE_EN
        if normalized == "ru" or normalized.startswith("ru_"):
            return LANGUAGE_RU
        # Известная, но не поддерживаемая локаль (например de_DE) -> русский.
        return LANGUAGE_RU
    return LANGUAGE_RU


def resolve_language(setting: str | None, locale_value: str | None = None) -> str:
    key = normalize_language(setting)
    if key in SUPPORTED_LANGUAGES:
        return key
    return detect_language(locale_value)


def _load_translation(language: str, localedir: Path | str | None = None) -> gettext.NullTranslations:
    directory = Path(localedir) if localedir is not None else LOCALE_DIR
    try:
        return gettext.translation(
            DOMAIN,
            localedir=str(directory),
            languages=[language],
            fallback=True,
        )
    except Exception:  # noqa: BLE001 - повреждённый/отсутствующий каталог не должен ронять UI
        return gettext.NullTranslations()


def set_language(setting: str | None = None, *, locale_value: str | None = None, localedir=None) -> str:
    """Устанавливает язык интерфейса и возвращает фактический (ru/en)."""
    normalized = normalize_language(setting)
    language = resolve_language(normalized, locale_value)
    translation = _load_translation(language, localedir)
    old_setting = _state["setting"]
    old_language = _state["language"]
    _state["setting"] = normalized
    _state["language"] = language
    _state["translation"] = translation
    if old_setting != normalized or old_language != language:
        _notify_listeners()
    return language


def register_listener(callback) -> None:
    """Регистрирует callback, вызываемый при смене языка интерфейса."""
    if callback not in _listeners:
        _listeners.append(callback)


def unregister_listener(callback) -> None:
    try:
        _listeners.remove(callback)
    except ValueError:
        pass


def _notify_listeners() -> None:
    import logging

    log = logging.getLogger(__name__)
    for callback in list(_listeners):
        try:
            callback()
        except Exception:  # noqa: BLE001 - ошибка одного окна не должна ломать остальные
            log.exception("ошибка обновления локализации")


def current_setting() -> str:
    return str(_state["setting"])


def current_language() -> str:
    return str(_state["language"])


def _(message: str) -> str:
    """Переводит строку на текущий язык интерфейса."""
    try:
        translated = _state["translation"].gettext(message)
    except Exception:  # noqa: BLE001
        translated = message
    if isinstance(translated, TranslatedText):
        return translated
    return TranslatedText(translated, message)


def msgid_of(text) -> str:
    return str(getattr(text, "msgid", text))


def render_message(message) -> str:
    """Повторно переводит сообщение, созданное через _().format(...)."""
    if isinstance(message, TranslatedText) and getattr(message, "msgid", None):
        try:
            template = _state["translation"].gettext(message.msgid)
            rendered = template.format(*message.args, **message.kwargs)
            return TranslatedText(rendered, message.msgid, message.args, message.kwargs)
        except Exception:  # noqa: BLE001
            return str(message)
    return str(message)


def ngettext(singular: str, plural: str, number: int) -> str:
    """Возвращает форму множественного числа для текущего языка."""
    try:
        return _state["translation"].ngettext(singular, plural, number)
    except Exception:  # noqa: BLE001
        return singular if number == 1 else plural


def translate_text(message: str, language: str | None = None, *, locale_value=None, localedir=None) -> str:
    """Переводит строку в указанном (или текущем) языке без смены состояния."""
    if language is None:
        return _(message)
    effective = resolve_language(language, locale_value)
    return _load_translation(effective, localedir).gettext(message)


# Русский — язык исходных msgid, поэтому до явной инициализации интерфейс остаётся русским.
set_language(LANGUAGE_AUTO)
