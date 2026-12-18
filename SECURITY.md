# Политика безопасности

[Русский](#русский) · [English](#english)

---

## Русский

### Поддерживаемые версии

| Версия | Статус |
|---|---|
| 0.3.1 | Текущая версия исходного кода; сообщения об уязвимостях принимаются |
| 0.2.5 и ранее | Исторические версии; исправления не гарантируются |

### Сообщение об уязвимости

Не сообщайте об уязвимостях безопасности в публичных GitHub issues, discussions или pull
request.

Используйте приватное сообщение об уязвимостях GitHub («Report a vulnerability» на вкладке
Security репозитория по адресу https://github.com/otetswoo/camera_recorder/security), если
оно включено. Если приватное сообщение недоступно, свяжитесь с владельцем репозитория через
способ связи, указанный в его профиле на GitHub, и попросите приватный канал; адрес
электронной почты проекта пока не опубликован.

Пожалуйста, укажите:

- затронутую версию и окружение;
- краткое описание проблемы и её последствий;
- шаги воспроизведения или минимальный proof of concept;
- могут ли быть затронуты персональные данные, записи, доступ к камере/микрофону или
  локальные файлы;
- любые предложенные меры снижения риска.

Не прикрепляйте реальные приватные записи, ключи, токены, файлы конфигурации или персональные
данные. Используйте синтетические образцы и скрывайте локальные пути и идентификаторы
устройств. Пожалуйста, дайте время на подтверждение и исправление до публичного раскрытия.

### Область охвата и примечания

Camera Recorder работает локально и не предоставляет облачных сервисов или сетевых функций.
К значимым областям безопасности относятся непреднамеренный доступ к камере/микрофону, работа
с путями, права доступа к файлам записей, разбор конфигурации, построение pipeline GStreamer,
небезопасное использование метаданных устройств, уязвимости зависимостей и упаковочные
скрипты.

Сборка Flatpak использует широкий доступ к устройствам (`--device=all`), поскольку отдельное
разрешение V4L2 недоступно; это описано в [README.md](README.md) и
[python/packaging/flatpak/README.md](python/packaging/flatpak/README.md). Диагностика и
журналы могут содержать локальные имена устройств и пути, поэтому проверяйте их перед
передачей.

Сообщения о недоступном оборудовании, синхронизации аудио/видео, визуальном отображении или
качестве кодека без последствий для безопасности являются обычными ошибками; используйте
трекер задач репозитория по адресу https://github.com/otetswoo/camera_recorder/issues.

---

## English

### Supported versions

| Version | Status |
|---|---|
| 0.3.1 | Current source version; security reports are accepted |
| 0.2.5 and earlier | Historical; fixes are not guaranteed |

### Reporting a vulnerability

Do not report security vulnerabilities in public GitHub issues, discussions or pull requests.

Use GitHub's private vulnerability reporting ("Report a vulnerability" in the
repository's Security tab at https://github.com/otetswoo/camera_recorder/security) if it is enabled. If private reporting is
unavailable, contact the repository owner through the contact method on their GitHub profile
and ask for a private channel; no project email address is published yet.

Please include:

- affected version and environment;
- a concise description of the issue and its impact;
- reproduction steps or a minimal proof of concept;
- whether personal data, recordings, camera/microphone access or local files can be affected;
- any suggested mitigation.

Do not attach real private recordings, keys, tokens, configuration files or personal data.
Use synthetic samples and redact local paths and device identifiers. Please allow time for
confirmation and a fix before public disclosure.

### Scope and notes

Camera Recorder runs locally and does not provide cloud services or network features. Relevant
security areas include unintended camera/microphone access, path handling, recording file
permissions, configuration parsing, GStreamer pipeline construction, unsafe use of device
metadata, dependency vulnerabilities and packaging scripts.

The Flatpak build uses broad device access (`--device=all`) because a separate V4L2 permission
is not available; this is documented in [README.md](README.md) and
[python/packaging/flatpak/README.md](python/packaging/flatpak/README.md). Diagnostics and logs
may contain local device names and paths, so review them before sharing.

Reports about unavailable hardware, audio/video synchronization, visual rendering or codec
quality without a security consequence are ordinary bugs; use the repository issue tracker
at https://github.com/otetswoo/camera_recorder/issues.
