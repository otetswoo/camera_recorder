# Changelog

## 0.3.0 — 2026-12-16
- Информация о потоке показывается существующим блоком в правом верхнем углу главного окна; переключатель «Показывать информацию о потоке» управляет его видимостью без отдельного окна.
- Индикатор микрофона заменён компактной иконкой с состояниями off/idle/active/error.
- Восстановлено размытие в RPM (зависимости OpenCV/NumPy) и сохранение настройки при недоступности компонентов.
- Главный экран: информационный блок в правом верхнем углу, блок управления сокращён до кнопки записи и индикаторов; убраны искусственные ограничения размеров окна, добавлена адаптивная компоновка по ширине и высоте без автоизменения размера при переключении режимов.
- Исправлено обновление кэша иконок hicolor и desktop-базы при установке/удалении RPM и DEB.
- Плавающее меню параметров записи убрано с главного экрана; все параметры записи доступны в окне настроек, включая ручной ввод разрешения.
- Единый Application ID `io.github.otetswoo.camerarecorder` для GTK/GApplication/D-Bus, desktop-файла, иконок, AppStream metainfo и Flatpak; добавлена symbolic-иконка; обновлены RPM/DEB/Flatpak/AppImage и миграция устаревших ресурсов.
- В окне настроек добавлен раздел «О приложении» с версией из `camera_recorder.__version__`.
- AppStream metainfo: добавлен homepage https://github.com/otetswoo/camera_recorder; штатная проверка appstreamcli проходит без предупреждений.
- RPM: release alt5; обновление кэша hicolor приведено к штатной команде ALT (gtk4-update-icon-cache --force --quiet --include-image-data), добавлены post-зависимости утилит кэширования.

- Оставлены ровно три профиля: «Минимальный», «Стандарт», «Высокое качество»; удалены дублирующие профили.
- Исправлено фактическое переключение режимов камеры: перечисление V4L2/GStreamer с форматами потока (YUYV, MJPG и др.), перестройка pipeline в фоне, проверка negotiated caps до отображения режима как активного.
- Добавлен ручной выбор разрешения, FPS и входного формата камеры, а также ручной ввод ширины/высоты с проверкой по возможностям устройства.
- Добавлены ручные настройки видеокодека, битрейта, контейнера, аудиокодека и аудиобитрейта; MP4/MKV/WebM, H.264/H.265/VP9, AAC/Opus; AV1 только при наличии кодировщика (в тестовой среде отсутствует).
- Конфигурация переведена на схему v2: `~/.config/camera-recorder/config.json` (с учётом `XDG_CONFIG_HOME`), атомарная запись, миграция v0/v1, отдельные режимы и настройки камер, `--reset-config`.
- Расширены интерфейс (профиль, режим, разрешение, FPS, формат, сведения о записи) и диагностика без GUI (кодеки, муксеры, форматы камер).
- Обновлены упаковочные метаданные 0.3.0; RPM больше не требует OpenCV/NumPy жёстко.


All notable user-visible changes to Camera Recorder are documented here. Versions follow
[Semantic Versioning](https://semver.org/). Git tags use the `v` prefix.

## [0.2.5] - 2026-12-16

### Added

- Universal Linux desktop support code path for GNOME, KDE Plasma and XFCE4 on X11 and Wayland
  using standard GTK4/GDK APIs; the application never forces `GDK_BACKEND`.
- Dependency preflight with actionable ALT Linux and Debian/Ubuntu package hints for PyGObject,
  GTK4/Gdk GI typelibs, GStreamer and GstApp.
- Extended `--diagnostics`: distribution/session details, actual GDK backend (X11, native
  Wayland, XWayland), GTK/GDK/GStreamer versions, required elements, HEVC/H.264/AAC codecs,
  MP4 muxer, V4L2 camera modes, PulseAudio/PipeWire/ALSA status and optional blur components.
- ALSA fallback audio source discovery through GStreamer DeviceMonitor and `alsasrc`.
- `--with-audio` for console and GUI self-tests.
- GTK 4.0-compatible fallback from `Gtk.FileDialog` (GTK 4.10+) to `Gtk.FileChooserNative`
  for folder selection.

### Fixed

- `--diagnostics`, `--list-devices` and `--self-test` no longer crash when PyGObject, GTK4,
  GStreamer, GstApp or NumPy is unavailable; missing components are reported with clear statuses.
- Package dependencies: added `libgst-plugins1.0-gir` and `gst-plugins-ugly1.0` for ALT RPM,
  `gir1.2-gst-plugins-base-1.0` and `gstreamer1.0-plugins-ugly` for DEB, and minimum versions.
- Recording pipeline now checks the PLAYING state, bus errors during start/stop and reports
  audio-branch failures in the UI; incomplete `.part` files are not presented as successful MP4s.
- Flatpak desktop/icon IDs, build directory cleanup and bundled license texts; RPM/DEB/AppImage
  include `LICENSES/Apache-2.0.txt`.
- Project metadata now names the author Vladimir Kalyuzhin (GPL-3.0-only remains the code license;
  the bundled model remains Apache-2.0).

## [0.2.4] - 2026-12-14

### Added

- Minimalist window movement over free areas, with edges, the panel and interactive controls
  excluded.
- Automatic minimalist window sizing that fits the video aspect ratio while preserving
  proportions and restoring the normal window size on exit.
- Adaptive control states (`large`, `medium`, `compact`, `tiny`) with compact buttons, spacing
  and hidden secondary labels.
- Background blur softness setting, softer mask edges and native linear blending.
- Rounded window content.

### Improved

- Background blur metrics now report mask, blur, blend and frame timings.
- Camera switching and aspect-ratio changes update the minimalist window size.

## [0.2.3] - 2026-12-14

### Fixed

- The background blur switch now finds local blur dependencies, refreshes its state and shows
  a clear reason when blur is unavailable.
- Manual focus now uses absolute V4L2 units, keeps the selected value while a request is in
  progress, ignores stale responses and is disabled while autofocus is active.
- Floating buttons have a light background with dark, high-contrast text and readable states.
- Recordings follow the XDG Videos directory, including Flatpak and self-test runs.
