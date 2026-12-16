# Camera Recorder 0.3.0 (Python)

Реализация приложения на Python 3, GTK4/PyGObject, GStreamer, V4L2 и
PulseAudio/PipeWire/ALSA. Проверенная среда — ALT Workstation 11.2, GNOME 48, Wayland,
x86_64; приложение использует стандартные GTK4/GDK API и рассчитано на GNOME, KDE Plasma
и XFCE4 в X11 и Wayland. Полное описание, установка, сборка и ограничения — в корневом
[README.ru.md](../README.ru.md) и [README.md](../README.md).

## Структура

```text
camera_recorder/        исходный код
tests/                  unit, integration, hardware, gui
docs/                   архитектура и отчёты о проверках
models/                 включённая модель размытия
data/                   desktop-файл и иконка
packaging/              RPM spec, DEB control, Flatpak manifest, launcher
scripts/                сборка RPM/DEB/AppImage и Flatpak, проверка структуры
research/               исследовательские скрипты; бинарные материалы не публикуются
requirements.txt        необязательные Python-зависимости размытия
```

## Системные зависимости ALT Linux 11

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

`libgtk4-gir` необходим для typelib Gtk-4.0/Gdk-4.0, `libgst-plugins1.0-gir` — для GstApp-1.0;
одного runtime-пакета `libgtk4` недостаточно. Для размытия фона дополнительно:
`python3-module-numpy`, `python3-module-opencv`.

## Запуск

```sh
cd python
python3 -m camera_recorder
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
```

## Тесты

Из корня репозитория:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

Если `pytest` не установлен в систему, можно использовать локальный каталог `.test-deps`:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

Аппаратные тесты требуют реальные камеры и микрофоны и не запускаются без
`CAMERA_RECORDER_HW=1`.

## Сборка

```sh
./python/scripts/build-all.sh       # RPM, DEB, AppImage
./python/scripts/build-flatpak.sh   # Flatpak
```

Артефакты создаются в `dist/`. Скрипты не устанавливают пакеты в систему. Для DEB, AppImage
и Flatpak необязательные зависимости размытия берутся из `python/.blur-deps`, если каталог
существует; для AppImage нужен `appimagetool` (путь можно задать через `APPIMAGETOOL`).

## Документация и лицензия

- [../README.ru.md](../README.ru.md), [../README.md](../README.md)
- [docs/architecture-python.md](docs/architecture-python.md)
- [docs/report-0.2.4.md](docs/report-0.2.4.md)
- [../CHANGELOG.md](../CHANGELOG.md)
- [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
- [../LICENSE](../LICENSE) — GNU GPL v3.0 only (`GPL-3.0-only`)
- [../LICENSES/Apache-2.0.txt](../LICENSES/Apache-2.0.txt) — лицензия модели MediaPipe
- Автор проекта: Vladimir Kalyuzhin
