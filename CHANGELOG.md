# Журнал изменений / Changelog

[Русский](#русский) · [English](#english)

---

## Русский

Все заметные для пользователя изменения Camera Recorder документированы здесь. Версии
следуют [семантическому версионированию (Semantic Versioning)](https://semver.org/). Начиная
со следующих релизов используется тег `vMAJOR.MINOR.PATCH`; исторический тег `0.3.0`
сохранён без изменений.

### 0.6.0 — 2026-12-28

- Добавлены режимы «Две камеры» и «Скринкаст»: переключение между одной камерой, двумя камерами и трансляцией экрана вынесено в шапку главного окна.
- В двухкамерном режиме выбираются основная и фронтальная камеры, доступны кнопка смены камер и настройка рамки-маски фронтальной камеры: форма (прямоугольник, скруглённый прямоугольник, круг), положение и размер 10–60 %.
- Скринкаст захватывает экран через PipeWire-портал (Wayland) или X11. Можно отключить веб-камеру в углу или выбрать её камеру, разрешение и FPS, задать разрешение и FPS записи, обратный отсчёт 0–10 секунд и экспорт GIF с частотой 5–30 кадров/с после остановки записи.
- В минимальном режиме размер окна задаётся ползунком от 5 до 100 % разрешения экрана; элементы интерфейса уменьшаются пропорционально, а предпросмотр заполняет окно без чёрных полей.
- Добавлен системный трей StatusNotifierItem с меню «Показать окно», «Начать/Остановить запись» и «Выход». Иконки трея сделаны для светлой и тёмной темы и меняются при начале записи.
- Качество записи (профиль и битрейт) настраивается отдельно для режимов «Одна камера», «Две камеры» и «Скринкаст».
- Размытие фона и фокус сохраняются отдельно для каждой камеры.
- Исправлено открытие папки записей через `xdg-open`/`gio open`, синхронизация переключателя камеры, индикация микрофона в XFCE4 и старом PulseAudio, а также артефакты при записи скринкаста: для экранного потока применяется нижний порог битрейта по разрешению и FPS.

### 0.5.0 — 2026-12-25

- Исправлена индикация состояния микрофона в главном окне: включённый микрофон отображается как активный, а громкий звук сопровождается заметной индикацией работы микрофона.
- Переключатели в настройках возвращены к нативному виду GNOME.
- В названия разделов настроек добавлены иконки, соответствующие каждому разделу.
- Исправлена клавиша «Пробел» после закрытия окна настроек: она снова запускает и останавливает запись, а не активирует последнюю нажатую пользователем кнопку.
- В описании проекта и релизных заметках формулировка о стиле интерфейса заменена на «современный дизайн».

### 0.4.0 — 2026-12-24

- Основной интерфейс переработан в современном дизайне: предпросмотр — главный элемент, тёмная плавающая капсула управления, аккуратная типографика и адаптивная компоновка.
- Настройки разбиты на 8 категорий и показывают одну страницу за раз; раздел «Интерфейс» (язык интерфейса и тема оформления) расположен перед «О приложении».
- Добавлена тема оформления (Автоматически / Светлый / Тёмный), сохраняемая в `config.json` (поле `theme`) и применяемая без перезапуска; исправлено переключение темы и устаревшее оформление элементов.
- Главное окно, настройки и диалоги получили единую современную шапку `Gtk.HeaderBar`; окно настроек больше не использует устаревшую рамку.
- Добавлен таймер длительности записи в капсуле и минималистичной панели, а также всплывающее уведомление «Файл сохранен {путь}» после сохранения видео.
- Улучшен подбор иконок (резервные варианты для микрофона и минималистичного режима); изолированный запуск сохраняет пользовательскую тему иконок.
- Пилотные варианты A и B удалены; вариант C стал основным интерфейсом приложения.
- Обновлены README, скриншоты, метаданные пакетов и локализация RU/EN.

### 0.3.3 — 2026-12-24

- Добавлены запуск и остановка записи клавишей «Пробел» в главном окне и в минималистичном режиме.
- Клавиша не срабатывает в полях ввода и на интерактивных элементах, с модификаторами и при удержании; обновлена документация (README, docs/usage).

### 0.3.2 — 2026-12-18

- Исправлено зависание окна настроек при выборе профиля Minimal/Standard/High: обновление `Gtk.DropDown` вынесено из синхронного обработчика `notify::selected`, быстрые последовательные выборы объединяются до последнего запроса; параметры камеры, микрофона и другие независимые настройки сохраняются.
- Добавлена пользовательская интеграция AppImage в `install.sh` (`--appimage`): установка в `~/.local/share/camera-recorder`, ярлык в меню приложений, иконки hicolor, обновление без root и очистка устаревших ресурсов.
- Усилена проверка кэша иконок hicolor в RPM и обновлён запуск AppImage через `XDG_DATA_DIRS`; исправление иконки проверено на уровне desktop-файла, Application ID и GTK.

### 0.3.1 — 2026-12-18

- Добавлена локализация интерфейса на русский и английский языки (ru/en); язык интерфейса определяется автоматически, может быть выбран в настройках и сохраняется в `config.json` (поле `language`).
- Язык переключается сразу во всех окнах и динамических сообщениях без перезапуска; при переключении во время записи GStreamer pipeline, камера, микрофон и параметры записи не затрагиваются.
- Настройка языка размещена первой строкой окна настроек; в автоматическом режиме показывается фактически используемый язык.
- Иконки приложения дополнены PNG 16×16, 24×24 и 32×32; RPM обновляет кэш hicolor в скриптах установки и при сбое обновления удаляет устаревший кэш, чтобы GTK заново просканировал установленные иконки.

### 0.3.0 — 2026-12-16

- Информация о потоке показывается существующим блоком в правом верхнем углу главного окна; переключатель «Показывать информацию о потоке» управляет его видимостью без отдельного окна.
- Индикатор микрофона заменён компактной иконкой с состояниями off/idle/active/error.
- Восстановлено размытие в RPM (зависимости OpenCV/NumPy) и сохранение настройки при недоступности компонентов.
- Главный экран: информационный блок в правом верхнем углу, блок управления сокращён до кнопки записи и индикаторов; убраны искусственные ограничения размеров окна, добавлена адаптивная компоновка по ширине и высоте без автоизменения размера при переключении режимов.
- Исправлено обновление кэша иконок hicolor и desktop-базы при установке/удалении RPM и DEB.
- Плавающее меню параметров записи убрано с главного экрана; все параметры записи доступны в окне настроек, включая ручной ввод разрешения.
- Единый Application ID `io.github.otetswoo.camerarecorder` для GTK/GApplication/D-Bus, desktop-файла, иконок, AppStream metainfo и Flatpak; добавлена symbolic-иконка; обновлены RPM/DEB/Flatpak/AppImage и миграция устаревших ресурсов прежнего Application ID.
- В окне настроек добавлен раздел «О приложении» с версией из `camera_recorder.__version__`.
- AppStream metainfo: добавлен homepage https://github.com/otetswoo/camera_recorder; штатная проверка appstreamcli проходит без предупреждений.
- RPM: release alt5; обновление кэша hicolor приведено к штатной команде ALT (gtk4-update-icon-cache --force --quiet --include-image-data), добавлены post-зависимости утилит кэширования.
- Оставлены ровно три профиля: «Минимальный», «Стандарт», «Высокое качество»; удалены дублирующие профили.
- Исправлено фактическое переключение режимов камеры: перечисление V4L2/GStreamer с форматами потока (YUYV, MJPG и др.), перестройка pipeline в фоне, проверка negotiated caps до отображения режима как активного.
- Добавлен ручной выбор разрешения, FPS и входного формата камеры, а также ручной ввод ширины/высоты с проверкой по возможностям устройства.
- Добавлены ручные настройки видеокодека, битрейта, контейнера, аудиокодека и аудиобитрейта; MP4/MKV/WebM, H.264/H.265/VP9, AAC/Opus; AV1 только при наличии кодировщика (в тестовой среде отсутствует).
- Конфигурация переведена на схему v2: `~/.config/camera-recorder/config.json` (с учётом `XDG_CONFIG_HOME`), атомарная запись, миграция v0/v1, отдельные режимы и настройки камер, `--reset-config`.
- Расширены интерфейс (профиль, режим, разрешение, FPS, формат, сведения о записи) и диагностика без GUI (кодеки, муксеры, форматы камер).
- Упаковочные метаданные 0.3.0 обновлены; для размытия фона RPM объявляет зависимости OpenCV/NumPy.

### 0.2.5 — 2026-12-16

#### Добавлено

- Универсальный код поддержки рабочего стола Linux для GNOME, KDE Plasma и XFCE4 на X11 и
  Wayland с использованием стандартных API GTK4/GDK; приложение никогда не принудительно
  задаёт `GDK_BACKEND`.
- Предварительная проверка зависимостей с практическими подсказками по пакетам ALT Linux и
  Debian/Ubuntu для PyGObject, GTK4/Gdk GI typelibs, GStreamer и GstApp.
- Расширенный `--diagnostics`: сведения о дистрибутиве/сеансе, фактический GDK-бэкенд (X11,
  нативный Wayland, XWayland), версии GTK/GDK/GStreamer, необходимые элементы, кодеки
  HEVC/H.264/AAC, муксер MP4, режимы камер V4L2, статус PulseAudio/PipeWire/ALSA и
  опциональные компоненты размытия.
- Обнаружение резервного аудиоисточника ALSA через GStreamer DeviceMonitor и `alsasrc`.
- `--with-audio` для консольных и GUI-самотестов.
- Совместимый с GTK 4.0 резервный переход от `Gtk.FileDialog` (GTK 4.10+) к
  `Gtk.FileChooserNative` для выбора папки.

#### Исправлено

- `--diagnostics`, `--list-devices` и `--self-test` больше не завершаются аварийно, когда
  недоступны PyGObject, GTK4, GStreamer, GstApp или NumPy; отсутствующие компоненты
  отображаются с понятными статусами.
- Зависимости пакетов: добавлены `libgst-plugins1.0-gir` и `gst-plugins-ugly1.0` для ALT RPM,
  `gir1.2-gst-plugins-base-1.0` и `gstreamer1.0-plugins-ugly` для DEB, а также минимальные
  версии.
- Pipeline записи теперь проверяет состояние PLAYING и ошибки шины при запуске/остановке и
  сообщает о сбоях аудиоветви в интерфейсе; незавершённые файлы `.part` не предъявляются как
  успешные MP4.
- Идентификаторы desktop/icon в Flatpak, очистка каталога сборки и включённые тексты лицензий;
  RPM/DEB/AppImage включают `LICENSES/Apache-2.0.txt`.
- Метаданные проекта теперь указывают автора Vladimir Kalyuzhin (лицензией кода остаётся
  GPL-3.0-only; включённая модель остаётся под Apache-2.0).

### 0.2.4 — 2026-12-14

#### Добавлено

- Минималистичное перемещение окна по свободным областям с исключением краёв, панели и
  интерактивных элементов управления.
- Автоматический минималистичный размер окна, подстраивающийся под соотношение сторон видео с
  сохранением пропорций и восстановлением обычного размера окна при выходе.
- Адаптивные состояния элементов управления (`large`, `medium`, `compact`, `tiny`) с
  компактными кнопками, отступами и скрытыми второстепенными подписями.
- Настройка мягкости фонового размытия, более мягкие края маски и нативное линейное
  смешивание.
- Скруглённое содержимое окна.

#### Улучшено

- Метрики фонового размытия теперь сообщают время маски, размытия, смешивания и кадра.
- Переключение камеры и изменение соотношения сторон обновляют минималистичный размер окна.

### 0.2.3 — 2026-12-14

#### Исправлено

- Переключатель фонового размытия теперь находит локальные зависимости размытия, обновляет своё
  состояние и показывает понятную причину, когда размытие недоступно.
- Ручная фокусировка теперь использует абсолютные единицы V4L2, сохраняет выбранное значение,
  пока запрос выполняется, игнорирует устаревшие ответы и отключается при активном
  автофокусе.
- Плавающие кнопки имеют светлый фон с тёмным высококонтрастным текстом и читаемыми
  состояниями.
- Записи следуют каталогу XDG Videos, включая Flatpak и запуски самотеста.

---

## English

All notable user-visible changes to Camera Recorder are documented here. Versions follow
[Semantic Versioning](https://semver.org/). Starting with subsequent releases, Git tags use
the `vMAJOR.MINOR.PATCH` format; the historical `0.3.0` tag is preserved unchanged.

### 0.6.0 — 2026-12-28

- Added Two cameras and Screencast modes: switching between one camera, two cameras and screen capture is available in the main window header.
- In Two cameras mode select the main and front cameras, swap them, and configure the front camera mask: shape (rectangle, rounded rectangle, circle), position and size 10–60 %.
- Screencast captures the screen through the PipeWire portal (Wayland) or X11. The corner webcam can be disabled or configured with its camera, resolution and FPS; recording resolution and FPS, a 0–10 s countdown and GIF export at 5–30 fps after stopping are also available.
- The minimal mode window size is set from 5 to 100 % of the screen resolution; interface elements scale proportionally and the preview fills the window without black bars.
- Added a StatusNotifierItem system tray with Show window, Start/Stop recording and Quit menu items. Tray icons are provided for light and dark themes and change while recording.
- Recording quality (profile and bitrate) is configured separately for Single camera, Two cameras and Screencast modes.
- Background blur and focus are stored separately for each camera.
- Fixed opening the recordings folder through `xdg-open`/`gio open`, camera switcher synchronization, microphone indication in XFCE4 and older PulseAudio, and screencast artifacts: the screen stream now has a minimum bitrate floor based on resolution and FPS.

### 0.5.0 — 2026-12-25

- Fixed microphone state indication in the main window: an enabled microphone is shown as active, and loud sound is accompanied by a noticeable microphone activity indication.
- Switches in Settings are returned to the native GNOME look.
- Icons matching each section are added to Settings section titles.
- Fixed the Space key after closing the Settings window: it again starts and stops recording instead of activating the last button pressed by the user.
- The interface style wording in the project description and release notes now says “modern design”.

### 0.4.0 — 2026-12-24

- Reworked the main interface with a modern design: the preview stays central, with a dark floating control capsule, restrained typography and an adaptive layout.
- Settings are split into 8 categories shown one page at a time; the Interface section (language and appearance theme) sits before About.
- Added the appearance theme (Automatic / Light / Dark), persisted in `config.json` (`theme`) and applied without a restart; fixed theme switching and stale element styling.
- The main window, Settings and dialogs now share a modern `Gtk.HeaderBar`; the Settings window no longer uses the outdated frame.
- Added a recording duration timer in the capsule and minimal panel, plus a saved-file popup notification “File saved {path}”.
- Improved icon fallback (microphone and minimal mode); isolated runs now preserve the user icon theme.
- Removed pilot variants A and B; variant C became the main application interface.
- Updated README, screenshots, package metadata and RU/EN localization.

### 0.3.3 — 2026-12-24

- Added start and stop recording with the `Space` key in the main window and minimalist mode.
- The key is ignored in input fields and on interactive controls, with modifiers, and while held; documentation updated (README, docs/usage).

### 0.3.2 — 2026-12-18

- Fixed the settings-window freeze when selecting Minimal/Standard/High profiles: `Gtk.DropDown` updates are moved out of the synchronous `notify::selected` handler and rapid selections are coalesced to the latest request; camera, microphone and other independent settings are preserved.
- Added user-level AppImage integration to `install.sh` (`--appimage`): installation into `~/.local/share/camera-recorder`, an applications-menu entry, hicolor icons, rootless updates and stale resource cleanup.
- Strengthened hicolor cache verification in the RPM and updated AppImage startup through `XDG_DATA_DIRS`; icon handling was verified at desktop-file, Application ID and GTK level.

### 0.3.1 — 2026-12-18

- Added Russian and English interface localization (ru/en); the interface language is detected automatically, can be selected in settings and is saved to `config.json` (the `language` field).
- The language switches immediately in all windows and dynamic messages without a restart; switching during recording does not touch the GStreamer pipeline, camera, microphone or recording settings.
- The language setting is the first row of the settings window; in automatic mode the effective language is displayed.
- App icons now include 16×16, 24×24 and 32×32 PNGs; the RPM refreshes the hicolor cache in its install scripts and removes a stale cache if refresh fails so GTK rescans installed icons.

### 0.3.0 — 2026-12-16

- Stream information is shown by the existing block in the upper-right corner of the main window; the "Show stream info" toggle controls its visibility without a separate window.
- The microphone indicator is replaced by a compact icon with off/idle/active/error states.
- Blur is restored in RPM (OpenCV/NumPy dependencies), and the setting is preserved when components are unavailable.
- Main screen: the info block is in the upper-right corner, the control block is reduced to the record button and indicators; artificial window size limits are removed, adaptive layout by width and height is added without auto-resizing when switching modes.
- Fixed the update of the hicolor icon cache and desktop database on RPM and DEB install/remove.
- The floating recording parameters menu is removed from the main screen; all recording parameters are available in the settings window, including manual resolution input.
- Unified Application ID `io.github.otetswoo.camerarecorder` for GTK/GApplication/D-Bus, the desktop file, icons, AppStream metainfo and Flatpak; a symbolic icon is added; RPM/DEB/Flatpak/AppImage and the migration of legacy resources of the previous Application ID are updated.
- An "About" section with the version from `camera_recorder.__version__` is added to the settings window.
- AppStream metainfo: homepage https://github.com/otetswoo/camera_recorder is added; the standard appstreamcli check passes without warnings.
- RPM: release alt5; hicolor cache update is switched to the standard ALT command (gtk4-update-icon-cache --force --quiet --include-image-data), and post-dependencies of cache utilities are added.
- Exactly three profiles remain: "Minimal", "Standard", "High quality"; duplicate profiles are removed.
- Fixed actual camera mode switching: V4L2/GStreamer enumeration with stream formats (YUYV, MJPG, etc.), background pipeline rebuild, and negotiated caps verification before a mode is shown as active.
- Added manual selection of camera resolution, FPS and input format, as well as manual width/height input checked against device capabilities.
- Added manual settings for video codec, bitrate, container, audio codec and audio bitrate; MP4/MKV/WebM, H.264/H.265/VP9, AAC/Opus; AV1 only when an encoder is available (absent in the test environment).
- Configuration moved to schema v2: `~/.config/camera-recorder/config.json` (respecting `XDG_CONFIG_HOME`), atomic write, v0/v1 migration, per-camera modes and settings, `--reset-config`.
- Extended the interface (profile, mode, resolution, FPS, format, recording details) and non-GUI diagnostics (codecs, muxers, camera formats).
- Updated 0.3.0 packaging metadata; the RPM package declares OpenCV/NumPy dependencies for background blur.

### 0.2.5 — 2026-12-16

#### Added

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

#### Fixed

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

### 0.2.4 — 2026-12-14

#### Added

- Minimalist window movement over free areas, with edges, the panel and interactive controls
  excluded.
- Automatic minimalist window sizing that fits the video aspect ratio while preserving
  proportions and restoring the normal window size on exit.
- Adaptive control states (`large`, `medium`, `compact`, `tiny`) with compact buttons, spacing
  and hidden secondary labels.
- Background blur softness setting, softer mask edges and native linear blending.
- Rounded window content.

#### Improved

- Background blur metrics now report mask, blur, blend and frame timings.
- Camera switching and aspect-ratio changes update the minimalist window size.

### 0.2.3 — 2026-12-14

#### Fixed

- The background blur switch now finds local blur dependencies, refreshes its state and shows
  a clear reason when blur is unavailable.
- Manual focus now uses absolute V4L2 units, keeps the selected value while a request is in
  progress, ignores stale responses and is disabled while autofocus is active.
- Floating buttons have a light background with dark, high-contrast text and readable states.
- Recordings follow the XDG Videos directory, including Flatpak and self-test runs.
