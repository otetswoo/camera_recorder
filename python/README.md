# Camera Recorder 0.3.2 (Python)

[Русский](#русский) / [English](#english)

## Русский

Реализация приложения на Python 3, GTK4/PyGObject, GStreamer, V4L2 и
PulseAudio/PipeWire/ALSA. Проверенная среда — ALT Workstation 11.2, GNOME 48, Wayland,
x86_64; приложение использует стандартные GTK4/GDK API и рассчитано на GNOME, KDE Plasma
и XFCE4 в X11 и Wayland. Полное описание, установка, сборка и ограничения — в корневом
[README.md](../README.md) (разделы на русском и английском языках).

### Структура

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

### Системные зависимости ALT Linux 11

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

`libgtk4-gir` необходим для typelib Gtk-4.0/Gdk-4.0, `libgst-plugins1.0-gir` — для GstApp-1.0;
одного runtime-пакета `libgtk4` недостаточно. Для размытия фона дополнительно:
`python3-module-numpy`, `python3-module-opencv`.

### Запуск

```sh
cd python
python3 -m camera_recorder
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
```

### Тесты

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

### Сборка

```sh
./python/scripts/build-all.sh       # RPM, DEB, AppImage
./python/scripts/build-flatpak.sh   # Flatpak
```

Артефакты создаются в `dist/`. Скрипты не устанавливают пакеты в систему. Для DEB, AppImage
и Flatpak необязательные зависимости размытия берутся из `python/.blur-deps`, если каталог
существует; для AppImage нужен `appimagetool` (путь можно задать через `APPIMAGETOOL`).

### Документация и лицензия

- [../README.md](../README.md) — единый README (русский / English)
- [docs/architecture-python.md](docs/architecture-python.md)
- [docs/report-0.2.4.md](docs/report-0.2.4.md)
- [../CHANGELOG.md](../CHANGELOG.md)
- [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
- [../LICENSE](../LICENSE) — GNU GPL v3.0 only (`GPL-3.0-only`)
- [../LICENSES/Apache-2.0.txt](../LICENSES/Apache-2.0.txt) — лицензия модели MediaPipe
- Автор проекта: Vladimir Kalyuzhin

## English

Implementation of the application using Python 3, GTK4/PyGObject, GStreamer, V4L2 and
PulseAudio/PipeWire/ALSA. The verified environment is ALT Workstation 11.2, GNOME 48, Wayland,
x86_64; the application uses standard GTK4/GDK APIs and is intended for GNOME, KDE Plasma
and XFCE4 on X11 and Wayland. The full description, installation, build and limitations are in the root
[README.md](../README.md) (Russian and English sections).

### Structure

```text
camera_recorder/        source code
tests/                  unit, integration, hardware, gui
docs/                   architecture and verification reports
models/                 bundled blur model
data/                   desktop file and icon
packaging/              RPM spec, DEB control, Flatpak manifest, launcher
scripts/                RPM/DEB/AppImage and Flatpak builds, structure check
research/               research scripts; binary assets are not published
requirements.txt        optional Python blur dependencies
```

### System dependencies for ALT Linux 11

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

`libgtk4-gir` is required for the Gtk-4.0/Gdk-4.0 typelibs, `libgst-plugins1.0-gir` is required for GstApp-1.0;
the runtime package `libgtk4` alone is not enough. For background blur, additionally:
`python3-module-numpy`, `python3-module-opencv`.

### Running

```sh
cd python
python3 -m camera_recorder
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
```

### Tests

From the repository root:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

If `pytest` is not installed system-wide, a local `.test-deps` directory can be used:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

Hardware tests require real cameras and microphones and do not run without
`CAMERA_RECORDER_HW=1`.

### Building

```sh
./python/scripts/build-all.sh       # RPM, DEB, AppImage
./python/scripts/build-flatpak.sh   # Flatpak
```

Artifacts are created in `dist/`. The scripts do not install packages into the system. For DEB, AppImage
and Flatpak, optional blur dependencies are taken from `python/.blur-deps` if the directory
exists; AppImage requires `appimagetool` (the path can be set via `APPIMAGETOOL`).

### Documentation and license

- [../README.md](../README.md) — main README (Russian / English)
- [docs/architecture-python.md](docs/architecture-python.md)
- [docs/report-0.2.4.md](docs/report-0.2.4.md)
- [../CHANGELOG.md](../CHANGELOG.md)
- [../THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
- [../LICENSE](../LICENSE) — GNU GPL v3.0 only (`GPL-3.0-only`)
- [../LICENSES/Apache-2.0.txt](../LICENSES/Apache-2.0.txt) — MediaPipe model license
- Project author: Vladimir Kalyuzhin
