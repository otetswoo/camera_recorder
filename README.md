# Camera Recorder

**A lightweight webcam recording application for Linux.**

[English](#english) · [Русский](#русский)

---

## English

### Overview

Camera Recorder is a Linux desktop application for previewing a webcam and recording video with audio. It is written in Python 3 with PyGObject, uses GTK4 for the interface and GStreamer for capture, preview and recording. The current source version is **0.3.0**; see [CHANGELOG.md](CHANGELOG.md) for the version history. The project is hosted at <https://github.com/otetswoo/camera_recorder>.

<!-- Add interface screenshots here later. -->

### Features

- V4L2 camera discovery through sysfs and GStreamer, with stable device IDs based on VID/PID/serial data when available and no hard-coded `/dev/videoN` paths.
- Camera switching and enumeration of supported video modes. Resolution, frame rate and input format (for example YUYV or MJPG) can be selected from the camera's reported capabilities; custom width/height is validated against the same mode list.
- Three recording profiles plus manual overrides for resolution, frame rate, input format, video codec, video bitrate, container, audio codec, audio bitrate, encoder, microphone and output folder.
- Optional audio recording from a selected microphone, with 0–200 % gain and a level display. PulseAudio, PipeWire through its Pulse compatibility layer, and ALSA sources are supported through GStreamer.
- Preview through `gtk4paintablesink`, with an `appsink` fallback when the GStreamer GTK4 sink is unavailable.
- V4L2 autofocus and manual focus controls on cameras that expose them; unsupported controls are disabled and the reason is shown.
- Optional background blur using the bundled MediaPipe Selfie Segmentation ONNX model with OpenCV DNN or ONNX Runtime.
- Inline stream-information block in the top-right corner of the preview area. The **Show stream information** switch in Settings controls this existing block; no separate window or application is created.
- Minimalist window mode (`F11` to toggle, `Esc` to leave), adaptive interface states based on the available width and height, and free window resizing without artificial size requests tied to the camera resolution.
- Per-camera settings stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`).
- Diagnostics and self-tests: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest`; self-tests accept `--with-audio`. Diagnostics work without a GUI and report missing components with package hints.

### Compatibility and tested configurations

The configuration verified in the available test environment is **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**. The environment had GTK 4.20.3, GStreamer 1.26.10, Python 3.12.13 and PyGObject 3.50.0.

| Area | Verification status |
|---|---|
| Wayland on GNOME 48 | Verified on ALT Workstation 11.2 |
| X11 | Tested only through XWayland when an X11 backend was forced externally by the test harness; native Xorg is unverified |
| KDE Plasma, XFCE4, ALT Education 11.2 | Not verified in the available test environment |
| Camera discovery, mode switching, preview and recording | Verified in development on V4L2/UVC hardware; the exact camera set is hardware-dependent |
| Recording with audio | Verified with the available microphone and AAC output |
| V4L2 focus | Supported for cameras that expose autofocus or absolute focus controls; availability depends on the camera |
| Background blur | Implemented with the bundled ONNX model and OpenCV DNN or ONNX Runtime; visual verification with a person in frame has not been performed |
| Minimalist mode and adaptive layout | Covered by the GUI self-test; mouse dragging and resizing have limited manual verification |

The application uses standard GTK4/GDK APIs and does not force `GDK_BACKEND`; GDK selects Wayland or X11 automatically. Generic V4L2/UVC cameras are expected to work, but individual camera models and device-specific behavior are not guaranteed. Camera models, serial numbers and machine-specific device paths are not published.

### Requirements and dependencies

- Python 3.10 or newer (verified with Python 3.12.13) and PyGObject.
- GTK4 runtime **and** the `Gtk-4.0`/`Gdk-4.0` GObject Introspection typelibs. The GTK4 runtime library alone is not sufficient.
  - ALT Linux: `libgtk4`, `libgtk4-gir`
  - Debian/Ubuntu: `gir1.2-gtk-4.0`
- GStreamer 1.20 or newer (verified with 1.26.10) with the `Gst-1.0` and `GstApp-1.0` typelibs and base, good, bad, ugly and libav plugin sets.
  - ALT Linux: `gstreamer1.0`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `gst-plugins-ugly1.0`, `gst-libav`
  - Debian/Ubuntu: `gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-ugly`, `gstreamer1.0-libav`
- `gst-plugin-gtk4` (ALT) or `gstreamer1.0-gtk4` (Debian/Ubuntu) is recommended for the `gtk4paintablesink` preview path. Without it, the application uses the `appsink` fallback.
- Working GStreamer encoders and parsers for the selected output format. The required plugins depend on the chosen video codec, audio codec and container; `--diagnostics` and `--verify-encoders` show what is available on the system.
- V4L2 access to `/dev/video*`. The user normally needs membership in the `video` group.
- Optional background blur: NumPy and either OpenCV (with ONNX DNN support) or ONNX Runtime. The bundled model is in `python/models/`. If these components are missing, the application reports why blur is unavailable; other functions continue to work.

### Installation

Version **0.3.0** is published in [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0). The release provides x86_64 packages:

- [RPM package](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-alt5.x86_64.rpm)
- [DEB package](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder_0.3.0_amd64.deb)
- [Flatpak bundle](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-x86_64.AppImage)

No remote package repository is provided; you can also build the packages from the source tree as described in [Building from source and packages](#building-from-source-and-packages).

#### Installing and updating from GitHub Releases (ALT Linux)

On ALT Linux, `install.sh` from the `main` branch downloads the RPM from the latest published GitHub Release, checks it and installs it with EPM. The installer is a standalone script; it is not part of the official EPM Play catalog and does not require it.

Install or update:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Running the same command again updates an installed older version to the latest published release. If the installed version is already current, the script makes no changes; if the installed version is newer than the latest release, the script does not downgrade automatically and asks for explicit confirmation (or requires `--allow-downgrade` in non-interactive use).

Requirements: ALT Linux; architecture `x86_64` or `aarch64` with a matching RPM published in the release (release 0.3.0 publishes an `x86_64` RPM only); utilities `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` and `epm`. Installing requires administrator rights via `sudo` or a root session.

The script downloads the package to a temporary directory, verifies the HTTP status and file size, and checks the SHA-256 checksum when the release publishes one. If no checksum is available, it warns that the package integrity was not verified cryptographically. The package is installed with `epm install /path/to/package.rpm`.

Additional modes:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

`--version` prints the latest available version, `--check` verifies the system, the selected package and its availability without installing, and `--help` shows usage.

To download an RPM manually, open the [latest release page](https://github.com/otetswoo/camera_recorder/releases/latest), download the `.rpm` file for your architecture and install it with administrator rights:

```sh
sudo epm install ./camera-recorder-<version>-alt<release>.<arch>.rpm
```

On ALT Linux, install the system dependencies as administrator. Use `sudo` if it is configured, or run the same package-manager command as root (for example after `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

For background blur, also install `python3-module-numpy` and `python3-module-opencv`. After downloading or building the RPM, install it with ALT's package manager (`apt-get` or `epm`) using administrator rights.

For Debian/Ubuntu, install the Python, GTK4 and GStreamer dependencies listed above; install `gstreamer1.0-gtk4` for the faster preview path and `python3-numpy`/`python3-opencv` if you want background blur. Install the downloaded or locally built `.deb` with `apt` or `dpkg` using administrator rights. The `.deb` package targets these base/GStreamer dependencies and does not require a GNOME or KDE desktop package; it has not been verified on a Debian/Ubuntu system in this test environment.

To install the Flatpak bundle from the release or a local build for the current user:

```sh
flatpak install --user dist/camera-recorder-0.3.0.flatpak
```

An AppImage can be made executable and started directly:

```sh
chmod +x camera-recorder-0.3.0-x86_64.AppImage
./camera-recorder-0.3.0-x86_64.AppImage
```

The AppImage is **not fully self-contained**: it uses the system Python, PyGObject/GIR typelibs, GTK4 and GStreamer stack. The required system dependencies must be installed on the target machine; on a minimal system without GTK4, use the RPM, DEB or Flatpak instead.

To run directly from the source tree, use:

```sh
cd python
python3 -m camera_recorder
```

From the repository root, `PYTHONPATH=python python3 -m camera_recorder` is equivalent.

### Running

```sh
python3 -m camera_recorder --version
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --verify-encoders
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
python3 -m camera_recorder --reset-config
```

`--reset-config` explicitly overwrites the user configuration. The remaining commands are read-only checks or self-tests; the self-test commands write their test recordings to the selected output directory. `--debug` enables more detailed logging.

If OpenCV or ONNX Runtime is not installed system-wide, place optional blur dependencies in `python/.blur-deps` (for example with `python3 -m pip install --target python/.blur-deps numpy opencv-python-headless onnxruntime`) or set `CAMERA_RECORDER_VENDOR` to a directory containing them. The application checks for the bundled model and reports the reason if blur cannot be enabled.

### Settings and profiles

The Settings window contains camera, recording, audio, focus, blur and application options:

- **Profiles:**
  - **Minimal** — smallest resolution supported by the camera, target 12 fps, low bitrate; automatic codec selection resolves to H.264.
  - **Standard** — target around 1280×720 at 25 fps and a moderate bitrate; automatic codec selection resolves to H.264.
  - **High quality** — up to 1920×1080 at 30 fps with a higher bitrate; automatic codec selection prefers H.265/HEVC when a working encoder is available.
  - The actual resolution and frame rate are bounded by the camera's supported modes. Manual changes mark the selected profile as modified; choosing a built-in profile again restores its defaults.
- **Camera and mode:** camera selection, resolution (including validated custom width/height), frame rate and camera input format. Changing camera, profile or mode is blocked during recording.
- **Video:** video codec (`auto`, H.264, H.265/HEVC, VP9 or AV1), bitrate, container (MP4, MKV or WebM) and encoder preference.
- **Supported output combinations** (when the corresponding GStreamer encoders, parsers and muxers are installed):
  - MP4: H.264 or H.265/HEVC video; AAC audio.
  - MKV: H.264, H.265/HEVC, VP9 or AV1 video; AAC or Opus audio.
  - WebM: VP9 or AV1 video; Opus audio.
  - MJPEG is supported as a camera input format, not as a final output codec. AV1, VP9 and Opus depend on installed GStreamer plugins and may be unavailable; incompatible combinations are rejected or replaced by a compatible choice with a warning.
- **Audio:** enable/disable recording, select a microphone, set gain up to 200 %, choose AAC or Opus and set the audio bitrate.
- **Focus:** autofocus and manual absolute focus for cameras that expose V4L2 focus controls.
- **Background blur:** enable/disable, strength, mask softness and quality mode. Availability depends on NumPy and OpenCV DNN or ONNX Runtime plus the bundled model; the saved preference is preserved if components are unavailable.
- **Stream information:** the **Show stream information** switch controls the existing inline block in the top-right corner of the main window. It applies immediately in preview and recording and is saved.
- **Output and information:** output folder, encoder preference, and the **About** section with the application version and project link.

Settings are stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`). The schema is version 2, writes use a temporary file, and per-camera profiles and focus values are keyed by the camera's stable ID. `--reset-config` is the explicit way to reset them.

### Building from source and packages

RPM, DEB and AppImage:

```sh
./python/scripts/build-all.sh
```

The script needs `rpmbuild`, `dpkg-deb`, Python 3 and an executable `appimagetool` (default path `build/appimage-tools/appimagetool-x86_64.AppImage`; override with `APPIMAGETOOL`). It does not install packages into the system. Artifacts are written to `dist/` with names based on `<version>`, for example `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` and `camera-recorder-<version>-x86_64.AppImage`.

DEB and AppImage include the optional vendor directory only when `python/.blur-deps` exists. The AppImage uses the system Python/GTK/GStreamer stack and therefore requires those dependencies on the target system, as described in [Installation](#installation).

Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

The script needs `flatpak` and the `org.gnome.Platform//48` runtime and writes `dist/camera-recorder-0.3.0.flatpak`. The Flatpak sandbox uses Wayland with X11 fallback, the PulseAudio socket for the microphone, `--device=all` for V4L2 `/dev/video*` (Flatpak has no separate V4L2 permission) and `--filesystem=xdg-videos`. Camera portal access is not used by GStreamer `v4l2src`; without `--device=all` or a working portal, camera access is unavailable and the application reports an error instead of crashing.

### Testing

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

The default suite contains unit tests for dependency detection, GDK backend classification (X11/Wayland/XWayland), diagnostics degradation without GStreamer, configuration migration and audio source selection, plus integration and GUI tests. Hardware tests are skipped unless `CAMERA_RECORDER_HW=1` is set; GUI tests are skipped when no graphical session is available. If `pytest` is not installed system-wide, the project-local fallback is:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI runs syntax checks, repository structure checks, `pytest` and a headless GUI test session on Ubuntu with GTK4, GStreamer and pytest dependencies. Unavailable hardware is reported as skipped, never as a synthetic pass.

### Limitations

- The published GitHub Release 0.3.0 contains x86_64 packages; other architectures and distributions are not covered by those assets.
- Native Xorg (without XWayland), KDE Plasma, XFCE4 and ALT Education 11.2 are not verified in the available test environment. Their compatibility is addressed in the source and package metadata, but they remain untested until tested on the target machines.
- Visual background-blur verification with a person in frame has not been performed.
- Actual mouse dragging of the minimalist window in GNOME Wayland is not automated; unit tests cover the `Gdk.Toplevel.begin_move` predicate and call path. Manual resizing across all adaptive ranges and the `tiny` state were not tested with a mouse; outer window corners depend on the compositor.
- 4:3 and aspect-ratio changes on real cameras were verified only by unit tests in the preparation environment; the available camera stream is 16:9.
- Generic camera compatibility, long recordings, USB reconnection, microphone hot-unplug and A/V synchronization require validation on target hardware.
- The RPM relies on system NumPy and OpenCV for blur; if they are missing, blur is unavailable. DEB/AppImage/Flatpak include optional vendor dependencies only when they are present during the build.
- AppImage relies on system GTK4/GStreamer/PyGObject typelibs and is not a fully self-contained bundle. Flatpak camera access uses broad `--device=all` because a V4L2 portal path is not available to GStreamer `v4l2src`.

### License and third-party components

Camera Recorder's own source code is licensed under **GNU GPL v3.0 only** (SPDX: `GPL-3.0-only`). The full official license text is in [LICENSE](LICENSE). Project author: Vladimir Kalyuzhin.

The bundled MediaPipe Selfie Segmentation model remains under its own license, Apache-2.0; see [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). Third-party libraries, tools, models and optional Python packages are listed with sources, versions, licenses and distribution notes in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). System libraries such as GTK, GStreamer and PyGObject are not bundled in the source repository or in the RPM; optional Python wheels bundled into DEB/AppImage/Flatpak retain their own licenses. The notices summarize metadata and do not replace the complete upstream license texts; license metadata and source URLs should be rechecked when dependencies or model versions change.

### Feedback and bug reports

Use the GitHub issue tracker for bug reports and feature requests: <https://github.com/otetswoo/camera_recorder/issues>. Do not report security vulnerabilities in public issues; follow [SECURITY.md](SECURITY.md) and use GitHub's private vulnerability reporting or contact the repository owner through their GitHub profile.

Documentation and development references:

- [python/README.md](python/README.md) — developer notes
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — architecture
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — 0.2.4 verification report
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — 0.2.3 report
- [CHANGELOG.md](CHANGELOG.md) — version history
- [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0) — published 0.3.0 packages
- [CONTRIBUTING.md](CONTRIBUTING.md) — development rules
- [SECURITY.md](SECURITY.md) — vulnerability reporting
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — third-party notices

---

## Русский

### Обзор

Camera Recorder — приложение для Linux для предпросмотра веб-камеры и записи видео со звуком. Оно написано на Python 3 с PyGObject, использует GTK4 для интерфейса и GStreamer для захвата, предпросмотра и записи. Текущая версия исходников — **0.3.0**; история изменений находится в [CHANGELOG.md](CHANGELOG.md). Проект размещён по адресу <https://github.com/otetswoo/camera_recorder>.

### Возможности

- Обнаружение V4L2-камер через sysfs и GStreamer; устойчивые ID устройств по VID/PID/serial, когда они доступны, без жёсткой привязки к `/dev/videoN`.
- Переключение камер и перечисление поддерживаемых видеорежимов. Разрешение, частота кадров и формат входного потока (например, YUYV или MJPG) выбираются из реальных возможностей камеры; ручной ввод ширины и высоты проверяется по тому же списку режимов.
- Три профиля записи и ручная настройка разрешения, частоты кадров, входного формата, видеокодека, видеобитрейта, контейнера, аудиокодека, аудиобитрейта, кодировщика, микрофона и папки сохранения.
- Необязательная запись звука с выбранного микрофона, усиление 0–200 % и отображение уровня. Источники PulseAudio, PipeWire через слой совместимости Pulse и ALSA поддерживаются через GStreamer.
- Предпросмотр через `gtk4paintablesink` с резервным вариантом `appsink`, если GTK4-приёмник GStreamer недоступен.
- Автофокус и ручной фокус V4L2 на камерах, которые предоставляют соответствующие элементы управления; недоступные элементы отключаются, причина показывается пользователю.
- Необязательное размытие фона с включённой моделью MediaPipe Selfie Segmentation ONNX через OpenCV DNN или ONNX Runtime.
- Встроенный блок информации о потоке в правом верхнем углу области предпросмотра. Переключатель «Показывать информацию о потоке» в настройках управляет именно этим существующим блоком; отдельное окно или приложение не создаются.
- Минималистичный режим окна (`F11` — переключение, `Esc` — выход), адаптивные состояния интерфейса по фактическим ширине и высоте и свободное изменение размеров окна без искусственных запросов размера, привязанных к разрешению камеры.
- Настройки по каждой камере сохраняются в `$XDG_CONFIG_HOME/camera-recorder/config.json` (обычно `~/.config/camera-recorder/config.json`).
- Диагностика и самопроверки: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest`; для самопроверки доступен `--with-audio`. Диагностика работает без GUI и сообщает об отсутствующих компонентах с подсказками по пакетам.

### Совместимость и проверенные конфигурации

Проверенная в доступной тестовой среде конфигурация — **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**. В окружении были GTK 4.20.3, GStreamer 1.26.10, Python 3.12.13 и PyGObject 3.50.0.

| Область | Статус проверки |
|---|---|
| Wayland в GNOME 48 | Проверено на ALT Workstation 11.2 |
| X11 | Проверялось только через XWayland при внешне заданном X11-backend со стороны тестового стенда; нативный Xorg не проверен |
| KDE Plasma, XFCE4, ALT Education 11.2 | В доступной тестовой среде не проверялись |
| Обнаружение камер, переключение режимов, предпросмотр и запись | Проверено при разработке на V4L2/UVC-оборудовании; конкретный набор камер зависит от оборудования |
| Запись со звуком | Проверена с доступным микрофоном и выходом AAC |
| Фокус V4L2 | Поддерживается на камерах с автофокусом или абсолютным ручным фокусом; доступность зависит от камеры |
| Размытие фона | Реализовано с включённой моделью ONNX и OpenCV DNN или ONNX Runtime; визуальная проверка с человеком в кадре не проводилась |
| Минималистичный режим и адаптивная компоновка | Проверяются GUI-самопроверкой; перетаскивание и изменение размера мышью проверены ограниченно |

Приложение использует стандартные API GTK4/GDK и не задаёт `GDK_BACKEND` принудительно; GDK сам выбирает Wayland или X11. Ожидается, что типовые V4L2/UVC-камеры будут работать, но совместимость конкретных моделей и поведение отдельных устройств не гарантируются. Модели камер, серийные номера и пути устройств конкретной машины не публикуются.

### Требования и зависимости

- Python 3.10 или новее (проверено с Python 3.12.13) и PyGObject.
- Runtime GTK4 **и** typelib-файлы GObject Introspection `Gtk-4.0`/`Gdk-4.0`. Одной runtime-библиотеки GTK4 недостаточно.
  - ALT Linux: `libgtk4`, `libgtk4-gir`
  - Debian/Ubuntu: `gir1.2-gtk-4.0`
- GStreamer 1.20 или новее (проверено с 1.26.10) с typelib-файлами `Gst-1.0` и `GstApp-1.0` и наборами плагинов base, good, bad, ugly и libav.
  - ALT Linux: `gstreamer1.0`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `gst-plugins-ugly1.0`, `gst-libav`
  - Debian/Ubuntu: `gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-ugly`, `gstreamer1.0-libav`
- `gst-plugin-gtk4` (ALT) или `gstreamer1.0-gtk4` (Debian/Ubuntu) рекомендуется для быстрого предпросмотра через `gtk4paintablesink`. Без него приложение использует резервный путь `appsink`.
- Рабочие кодировщики и парсеры GStreamer для выбранного формата вывода. Необходимые плагины зависят от выбранного видеокодека, аудиокодека и контейнера; `--diagnostics` и `--verify-encoders` показывают, что доступно в системе.
- Доступ к `/dev/video*` через V4L2. Пользователь обычно должен входить в группу `video`.
- Необязательное размытие фона: NumPy и один из вариантов — OpenCV с поддержкой ONNX DNN или ONNX Runtime. Включённая модель находится в `python/models/`. Если компоненты отсутствуют, приложение сообщает причину недоступности размытия; остальные функции продолжают работать.

### Установка

Версия **0.3.0** опубликована в [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0). В релизе доступны пакеты для x86_64:

- [RPM-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-alt5.x86_64.rpm)
- [DEB-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder_0.3.0_amd64.deb)
- [Flatpak-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-x86_64.AppImage)

Удалённый репозиторий пакетов не предоставляется; пакеты также можно собрать из исходников, как описано в разделе [Сборка из исходников и пакеты](#сборка-из-исходников-и-пакеты).

#### Установка и обновление из GitHub Releases (ALT Linux)

В ALT Linux скрипт `install.sh` из ветки `main` скачивает RPM из последнего опубликованного GitHub Release, проверяет его и устанавливает через EPM. Установщик — отдельный скрипт; он не входит в официальный каталог EPM Play и не требует его.

Установка или обновление:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Повторный запуск той же команды обновляет установленную старую версию до последнего опубликованного релиза. Если установленная версия уже актуальна, скрипт ничего не меняет; если установленная версия новее доступного релиза, автоматическое понижение версии не выполняется — скрипт запрашивает явное подтверждение (для неинтерактивного запуска требуется `--allow-downgrade`).

Требования: ALT Linux; архитектура `x86_64` или `aarch64` при наличии соответствующего RPM в релизе (в релизе 0.3.0 опубликован только RPM для `x86_64`); утилиты `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` и `epm`. Для установки нужны права администратора через `sudo` или сеанс root.

Скрипт скачивает пакет во временный каталог, проверяет HTTP-статус и размер файла, а также SHA-256, если релиз публикует контрольную сумму. Если контрольная сумма отсутствует, скрипт предупреждает, что целостность пакета криптографически не проверялась. Установка выполняется командой `epm install /путь/к/пакету.rpm`.

Дополнительные режимы:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

`--version` показывает последнюю доступную версию, `--check` проверяет систему, выбранный пакет и его доступность без установки, `--help` показывает справку.

Чтобы скачать RPM вручную, откройте [страницу последнего релиза](https://github.com/otetswoo/camera_recorder/releases/latest), скачайте `.rpm` для своей архитектуры и установите его с правами администратора:

```sh
sudo epm install ./camera-recorder-<версия>-alt<выпуск>.<архитектура>.rpm
```

В ALT Linux установите системные зависимости с правами администратора. Используйте `sudo`, если он настроен, или выполните ту же команду пакетного менеджера от root (например, после `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

Для размытия фона дополнительно установите `python3-module-numpy` и `python3-module-opencv`. После загрузки или сборки RPM установите его штатным пакетным менеджером ALT (`apt-get` или `epm`) с правами администратора.

Для Debian/Ubuntu установите перечисленные выше зависимости Python, GTK4 и GStreamer; для более быстрого предпросмотра установите `gstreamer1.0-gtk4`, а для размытия фона — `python3-numpy` и `python3-opencv`. Загруженный или локально собранный `.deb` устанавливайте через `apt` или `dpkg` с правами администратора. Пакет `.deb` рассчитан на указанные базовые зависимости и плагины GStreamer и не требует пакетов рабочего стола GNOME или KDE; в данной тестовой среде он не проверялся на Debian/Ubuntu.

Чтобы установить Flatpak-пакет из релиза или локальной сборки для текущего пользователя:

```sh
flatpak install --user dist/camera-recorder-0.3.0.flatpak
```

AppImage можно сделать исполняемым и запустить напрямую:

```sh
chmod +x camera-recorder-0.3.0-x86_64.AppImage
./camera-recorder-0.3.0-x86_64.AppImage
```

AppImage **не является полностью автономным**: он использует системный стек Python, PyGObject/GIR, GTK4 и GStreamer. Необходимые системные зависимости должны быть установлены на целевой машине; на минимальной системе без GTK4 используйте RPM, DEB или Flatpak.

Для запуска непосредственно из дерева исходников:

```sh
cd python
python3 -m camera_recorder
```

Из корня репозитория эквивалентная команда — `PYTHONPATH=python python3 -m camera_recorder`.

### Запуск

```sh
python3 -m camera_recorder --version
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --verify-encoders
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
python3 -m camera_recorder --reset-config
```

Команда `--reset-config` явно перезаписывает пользовательскую конфигурацию. Остальные команды являются проверками или самопроверками; команды `--self-test` записывают тестовые файлы в указанный каталог вывода. `--debug` включает более подробный журнал.

Если OpenCV или ONNX Runtime не установлены в систему, поместите необязательные зависимости размытия в `python/.blur-deps` (например, командой `python3 -m pip install --target python/.blur-deps numpy opencv-python-headless onnxruntime`) или укажите `CAMERA_RECORDER_VENDOR` на каталог с ними. Приложение проверяет наличие включённой модели и сообщает причину, если размытие нельзя включить.

### Настройки и профили

Окно настроек содержит параметры камеры, записи, звука, фокуса, размытия и приложения:

- **Профили:**
  - **Минимальный** — минимальное разрешение, поддерживаемое камерой, целевая частота 12 кадров/с и низкий битрейт; автоматический выбор кодека даёт H.264.
  - **Стандарт** — ориентировочно 1280×720 при 25 кадрах/с и умеренный битрейт; автоматический выбор кодека даёт H.264.
  - **Высокое качество** — до 1920×1080 при 30 кадрах/с и повышенный битрейт; автоматический выбор предпочитает H.265/HEVC, если доступен рабочий кодировщик.
  - Фактические разрешение и частота кадров ограничены поддерживаемыми режимами камеры. Ручное изменение помечает выбранный профиль как изменённый; повторный выбор встроенного профиля возвращает его значения по умолчанию.
- **Камера и режим:** выбор камеры, разрешение (включая проверенный ручной ввод ширины и высоты), частота кадров и формат входного потока. Смена камеры, профиля или режима во время записи запрещена.
- **Видео:** видеокодек (`auto`, H.264, H.265/HEVC, VP9 или AV1), битрейт, контейнер (MP4, MKV или WebM) и предпочтительный кодировщик.
- **Поддерживаемые сочетания вывода** (при наличии соответствующих кодировщиков, парсеров и муксеров GStreamer):
  - MP4: видео H.264 или H.265/HEVC; звук AAC.
  - MKV: видео H.264, H.265/HEVC, VP9 или AV1; звук AAC или Opus.
  - WebM: видео VP9 или AV1; звук Opus.
  - MJPEG поддерживается как формат входного потока камеры, а не как итоговый кодек. AV1, VP9 и Opus зависят от установленных плагинов GStreamer и могут быть недоступны; несовместимые сочетания отклоняются или заменяются совместимым вариантом с предупреждением.
- **Звук:** включение и отключение записи, выбор микрофона, усиление до 200 %, выбор AAC или Opus и аудиобитрейт.
- **Фокус:** автофокус и ручной абсолютный фокус для камер с элементами управления V4L2.
- **Размытие фона:** включение/отключение, сила, мягкость границы и режим качества маски. Доступность зависит от NumPy и OpenCV DNN или ONNX Runtime вместе с включённой моделью; при недоступности компонентов сохранённая настройка не сбрасывается.
- **Информация о потоке:** переключатель «Показывать информацию о потоке» управляет существующим встроенным блоком в правом верхнем углу главного окна. Изменение применяется сразу в предпросмотре и записи и сохраняется.
- **Вывод и сведения:** папка сохранения, предпочтительный кодировщик и раздел «О приложении» с версией приложения и ссылкой на проект.

Настройки хранятся в `$XDG_CONFIG_HOME/camera-recorder/config.json` (обычно `~/.config/camera-recorder/config.json`). Схема имеет версию 2, запись выполняется атомарно через временный файл, а профили и параметры фокуса каждой камеры привязаны к её устойчивому ID. Явный способ сброса — `--reset-config`.

### Сборка из исходников и пакеты

RPM, DEB и AppImage:

```sh
./python/scripts/build-all.sh
```

Скрипту нужны `rpmbuild`, `dpkg-deb`, Python 3 и исполняемый `appimagetool` (путь по умолчанию — `build/appimage-tools/appimagetool-x86_64.AppImage`; можно задать `APPIMAGETOOL`). Скрипт не устанавливает пакеты в систему. Артефакты создаются в `dist/` с именами на основе `<version>`, например `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` и `camera-recorder-<version>-x86_64.AppImage`.

DEB и AppImage включают необязательный каталог vendor только при наличии `python/.blur-deps`. AppImage использует системный стек Python/GTK/GStreamer и требует соответствующих зависимостей на целевой системе, как описано в разделе [Установка](#установка).

Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

Скрипту нужны `flatpak` и runtime `org.gnome.Platform//48`; результат — `dist/camera-recorder-0.3.0.flatpak`. Sandbox Flatpak использует Wayland с резервным X11, сокет PulseAudio для микрофона, `--device=all` для V4L2 `/dev/video*` (отдельного V4L2-разрешения Flatpak нет) и `--filesystem=xdg-videos`. Camera Portal не используется GStreamer `v4l2src`; без `--device=all` или рабочего портала камера недоступна, и приложение сообщает об ошибке, а не завершается аварийно.

### Тестирование

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

Базовый набор включает unit-тесты определения зависимостей, классификации GDK backend (X11/Wayland/XWayland), деградации диагностики без GStreamer, миграции конфигурации и выбора аудиоисточников, а также интеграционные и GUI-тесты. Аппаратные тесты пропускаются, если не задан `CAMERA_RECORDER_HW=1`; GUI-тесты пропускаются при отсутствии графической сессии. Если `pytest` не установлен в систему, доступен локальный вариант:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI выполняет проверку синтаксиса, проверку структуры репозитория, `pytest` и headless GUI-сеанс на Ubuntu с GTK4, GStreamer и pytest. Недоступное оборудование отмечается как пропущенное и никогда не заменяется синтетическим успехом.

### Ограничения

- В опубликованном GitHub Release 0.3.0 содержатся пакеты для x86_64; другие архитектуры и дистрибутивы этими файлами не охвачены.
- Нативные Xorg (без XWayland), KDE Plasma, XFCE4 и ALT Education 11.2 не проверялись в доступной тестовой среде. Совместимость учитывается в коде и метаданных пакетов, но остаётся непроверенной до испытаний на целевых машинах.
- Визуальная проверка размытия фона с человеком в кадре не проводилась.
- Фактическое перетаскивание минималистичного окна мышью в GNOME Wayland не автоматизировано; модульные тесты проверяют предикат и вызов `Gdk.Toplevel.begin_move`. Ручное изменение размера окна во всех адаптивных диапазонах и состояние `tiny` не проверялись мышью; внешние углы окна зависят от композитора.
- 4:3 и смена соотношения сторон реальных камер проверялись только модульными тестами в среде подготовки; доступный поток камеры — 16:9.
- Требуют проверки на целевом оборудовании: общая совместимость камер, длительные записи, переподключение USB, отключение микрофона и синхронизация A/V.
- RPM рассчитывает на системные NumPy и OpenCV для размытия; при их отсутствии размытие недоступно. DEB/AppImage/Flatpak включают необязательные vendor-зависимости только в том случае, если они присутствуют при сборке.
- AppImage зависит от системных GTK4/GStreamer/PyGObject typelib и не является полностью автономным. Flatpak использует широкое `--device=all`, так как путь Camera Portal недоступен для GStreamer `v4l2src`.

### Лицензия и сторонние компоненты

Собственный исходный код Camera Recorder распространяется под **GNU GPL v3.0 only** (SPDX: `GPL-3.0-only`). Полный официальный текст лицензии находится в [LICENSE](LICENSE). Автор проекта: Vladimir Kalyuzhin.

Включённая модель MediaPipe Selfie Segmentation распространяется под собственной лицензией Apache-2.0; см. [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). Сторонние библиотеки, инструменты, модели и необязательные Python-пакеты перечислены с источниками, версиями, лицензиями и примечаниями о поставке в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Системные библиотеки, такие как GTK, GStreamer и PyGObject, не входят в исходный репозиторий или RPM; необязательные Python-колёса, включаемые в DEB/AppImage/Flatpak, сохраняют собственные лицензии. Уведомления обобщают метаданные и не заменяют полные тексты лицензий upstream; метаданные лицензий и исходные URL следует перепроверять при обновлении зависимостей или версии модели.

### Обратная связь и сообщения об ошибках

Для сообщений об ошибках и предложений используйте трекер задач GitHub: <https://github.com/otetswoo/camera_recorder/issues>. Не сообщайте об уязвимостях в публичных issues; следуйте [SECURITY.md](SECURITY.md) и используйте приватное сообщение об уязвимостях GitHub или связь с владельцем репозитория через его профиль GitHub.

Документация и материалы для разработки:

- [python/README.md](python/README.md) — заметки разработчика
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — архитектура
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — отчёт о проверке 0.2.4
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — отчёт 0.2.3
- [CHANGELOG.md](CHANGELOG.md) — история версий
- [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0) — опубликованные пакеты 0.3.0
- [CONTRIBUTING.md](CONTRIBUTING.md) — правила разработки
- [SECURITY.md](SECURITY.md) — сообщение об уязвимостях
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — уведомления о сторонних компонентах
