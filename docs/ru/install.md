[README.ru.md](../../README.ru.md) · [English](../install.md) · [Установка](install.md) · [Использование](usage.md) · [Сборка](building.md) · [Устранение проблем](troubleshooting.md)

---

# Установка Camera Recorder

Camera Recorder — приложение для предпросмотра веб-камеры и записи видео со звуком в Linux. Текущая версия исходников — **0.5.0**. Репозиторий проекта: <https://github.com/otetswoo/camera_recorder>.

## Требования

Кратко для запуска приложения нужны:

- Python 3.10 или новее и PyGObject.
- Runtime GTK4 **и** typelib-файлы GObject Introspection `Gtk-4.0`/`Gdk-4.0`.
- GStreamer 1.20 или новее с typelib-файлами `Gst-1.0` и `GstApp-1.0` и наборами плагинов base, good, bad, ugly и libav.
- Доступ к `/dev/video*` через V4L2 (обычно пользователь должен входить в группу `video`).
- Для необязательного размытия фона — NumPy и OpenCV с поддержкой ONNX DNN или ONNX Runtime.

Полный список требований, названия пакетов для ALT Linux и Debian/Ubuntu, а также таблица проверенных платформ и статусов находятся в разделе [Требования и поддерживаемые платформы](building.md#требования-и-поддерживаемые-платформы).

В опубликованных релизах пакеты собраны только для архитектуры `x86_64`. Установщик `install.sh` поддерживает архитектуры `x86_64` и `aarch64` при условии, что в релизе действительно опубликован соответствующий RPM.

## Установка

Последний опубликованный релиз — **v0.5.0** (опубликован 2026-12-25): [страница релиза v0.5.0](https://github.com/otetswoo/camera_recorder/releases/tag/v0.5.0). В релизе доступны пакеты для x86_64:

- [RPM-пакет](https://github.com/otetswoo/camera_recorder/releases/download/v0.5.0/camera-recorder-0.5.0-alt1.x86_64.rpm)
- [DEB-пакет](https://github.com/otetswoo/camera_recorder/releases/download/v0.5.0/camera-recorder_0.5.0_amd64.deb)
- [Flatpak-пакет](https://github.com/otetswoo/camera_recorder/releases/download/v0.5.0/camera-recorder-0.5.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/v0.5.0/camera-recorder-0.5.0-x86_64.AppImage)
- [SHA256SUMS](https://github.com/otetswoo/camera_recorder/releases/download/v0.5.0/SHA256SUMS)

Удалённый репозиторий пакетов не предоставляется; пакеты также можно собрать из исходников, как описано в разделе [Сборка из исходников](building.md).

### Установка и обновление через install.sh (ALT Linux)

В ALT Linux скрипт `install.sh` из ветки `main` скачивает RPM из последнего опубликованного GitHub Release, проверяет его и устанавливает через `apt-get`. Установщик — отдельный скрипт; EPM ему не нужен.

Установка или обновление одной командой:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Повторный запуск той же команды обновляет установленную старую версию до последнего опубликованного релиза. Если установленная версия уже актуальна, скрипт ничего не меняет; если установленная версия новее доступного релиза, автоматическое понижение версии не выполняется — скрипт запрашивает явное подтверждение (для неинтерактивного запуска требуется `--allow-downgrade`).

Для установки AppImage в домашний каталог пользователя без root, с ярлыком в меню приложений и иконками hicolor, используйте:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --appimage
```

Требования установщика:

- ALT Linux;
- архитектура `x86_64` или `aarch64` при наличии соответствующего RPM в релизе (в текущих релизах опубликован только RPM для `x86_64`);
- утилиты `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` и `apt-get`;
- права администратора через `sudo` или сеанс root.

Скрипт скачивает пакет во временный каталог, проверяет HTTP-статус и размер файла, а также SHA-256, если релиз публикует контрольную сумму в отдельном файле или описании. Если контрольная сумма отсутствует, скрипт предупреждает, что целостность пакета криптографически не проверялась; в релизе v0.5.0 опубликован файл `SHA256SUMS`. Установка выполняется командой `apt-get install -y /путь/к/пакету.rpm`; при явно разрешённом понижении версии добавляется опция `-o APT::Get::allow-downgrade=true`.

Дополнительные режимы установщика:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

| Параметр | Назначение |
|---|---|
| `--version` | Показывает последнюю доступную версию |
| `--check` | Проверяет систему, выбранный пакет и его доступность без установки |
| `--help` | Показывает справку |
| `--appimage` | Устанавливает AppImage в домашний каталог пользователя без root |
| `--allow-downgrade` | Разрешает понижение версии без интерактивного подтверждения |

### Ручная установка RPM (ALT Linux)

Чтобы установить RPM вручную, откройте [страницу последнего релиза](https://github.com/otetswoo/camera_recorder/releases/latest), скачайте `.rpm` для своей архитектуры и установите его с правами администратора:

```sh
sudo apt-get install ./camera-recorder-<версия>-alt<выпуск>.<архитектура>.rpm
```

Системные зависимости для ALT Linux перечислены в разделе [Требования к окружению](building.md#требования-к-окружению). RPM-пакет 0.5.0 объявляет зависимости для размытия фона (`python3-module-numpy` и `python3-module-opencv`), включает полный набор иконок hicolor (PNG 16/24/32/48/64/128/256 и масштабируемые SVG) и обновляет кэш иконок и базу desktop-файлов при установке и удалении.

### Установка DEB (Debian/Ubuntu)

Для Debian/Ubuntu установите зависимости Python, GTK4 и GStreamer из раздела [Требования к окружению](building.md#требования-к-окружению); для более быстрого предпросмотра установите `gstreamer1.0-gtk4`, а для размытия фона — `python3-numpy` и `python3-opencv`. Загруженный или локально собранный `.deb` устанавливайте через `apt` или `dpkg` с правами администратора. Пакет `.deb` рассчитан на указанные базовые зависимости и плагины GStreamer и не требует пакетов рабочего стола GNOME или KDE; в тестовой среде проекта он не проверялся на Debian/Ubuntu.

### Установка Flatpak

Чтобы установить Flatpak-пакет из релиза или локальной сборки для текущего пользователя:

```sh
flatpak install --user dist/camera-recorder-0.5.0.flatpak
```

### Запуск AppImage

AppImage можно сделать исполняемым и запустить напрямую:

```sh
chmod +x camera-recorder-0.5.0-x86_64.AppImage
./camera-recorder-0.5.0-x86_64.AppImage
```

AppImage **не является полностью автономным**: он использует системный стек Python, PyGObject/GIR, GTK4 и GStreamer. Необходимые системные зависимости должны быть установлены на целевой машине; на минимальной системе без GTK4 используйте RPM, DEB или Flatpak.

---

[Назад к README](../../README.ru.md)
