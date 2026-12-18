# Camera Recorder

[Русский](#русская-версия) · [English](#english-version)

---

## Русская версия

### 1. Название проекта

**Camera Recorder** — приложение для предпросмотра веб-камеры и записи видео со звуком в Linux.

Текущая версия исходников — **0.3.2**. Репозиторий проекта: <https://github.com/otetswoo/camera_recorder>.

### 2. Краткое описание

Camera Recorder написано на Python 3 с PyGObject, использует GTK4 для интерфейса и GStreamer для захвата, предпросмотра и записи. Приложение позволяет выбрать камеру и режим, записать видео с дополнительным звуком через PulseAudio, PipeWire (через слой совместимости Pulse) или ALSA, настроить фокус через V4L2 и применить необязательное размытие фона с помощью включённой ONNX-модели.

Проект распространяется под лицензией **GNU GPL v3.0 only** (`GPL-3.0-only`); встроенная модель MediaPipe Selfie Segmentation распространяется под Apache-2.0. История изменений находится в [CHANGELOG.md](CHANGELOG.md).

### 3. Основные возможности

- Обнаружение V4L2-камер через sysfs и GStreamer с устойчивыми ID устройств по VID/PID/serial, когда они доступны; жёсткой привязки к `/dev/videoN` нет.
- Переключение камер и перечисление поддерживаемых видеорежимов. Разрешение, частота кадров и формат входного потока (например, YUYV или MJPG) выбираются из реальных возможностей камеры; ручной ввод ширины и высоты проверяется по тому же списку режимов.
- Три профиля записи — «Минимальный», «Стандарт» и «Высокое качество» — и ручные настройки разрешения, частоты кадров, входного формата, видеокодека, видеобитрейта, контейнера, аудиокодека, аудиобитрейта, кодировщика, микрофона и папки сохранения.
- Необязательная запись звука с выбранного микрофона, усиление 0–200 % и отображение уровня. Источники PulseAudio, PipeWire через слой совместимости Pulse и ALSA поддерживаются через GStreamer.
- Предпросмотр через `gtk4paintablesink` с резервным вариантом `appsink`, если GTK4-приёмник GStreamer недоступен.
- Автофокус и ручной фокус V4L2 на камерах, которые предоставляют соответствующие элементы управления; недоступные элементы отключаются, а причина показывается пользователю.
- Необязательное размытие фона с включённой моделью MediaPipe Selfie Segmentation ONNX через OpenCV DNN или ONNX Runtime. Настройка сохраняется, даже если компоненты временно недоступны.
- Встроенный блок информации о потоке в правом верхнем углу области предпросмотра. Переключатель «Показывать информацию о потоке» в окне настроек управляет именно этим существующим блоком; отдельное окно или приложение не создаются.
- Минималистичный режим окна (`F11` — переключение, `Esc` — выход), адаптивные состояния интерфейса по фактическим ширине и высоте и свободное изменение размеров окна без искусственных ограничений, привязанных к разрешению камеры.
- Настройки по каждой камере сохраняются в `$XDG_CONFIG_HOME/camera-recorder/config.json` (обычно `~/.config/camera-recorder/config.json`).
- Диагностика и самопроверки работают без GUI и сообщают о недостающих компонентах с подсказками по пакетам: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest`; для самопроверок доступен `--with-audio`.

## Скриншоты

### Главное окно
![Главное окно Camera Recorder](docs/images/camera-recorder-main.png)

### Настройки
![Настройки Camera Recorder](docs/images/camera-recorder-settings.png)

### Примеры запуска проверок

Примеры запуска проверок из командной строки (для запуска из дерева исходников):

```sh
PYTHONPATH=python python3 -m camera_recorder --version
PYTHONPATH=python python3 -m camera_recorder --diagnostics
PYTHONPATH=python python3 -m camera_recorder --list-devices
PYTHONPATH=python python3 -m camera_recorder --self-test --test-source --seconds 3
```

Для установленного пакета или приложения из меню используется обычный запуск `camera-recorder` без префикса `PYTHONPATH`.

### 5. Требования и поддерживаемые платформы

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

Требования к окружению:

- Python 3.10 или новее (проверено с Python 3.12.13) и PyGObject.
- Runtime GTK4 **и** typelib-файлы GObject Introspection `Gtk-4.0`/`Gdk-4.0`. Одной runtime-библиотеки GTK4 недостаточно.
  - ALT Linux: `libgtk4`, `libgtk4-gir`
  - Debian/Ubuntu: `gir1.2-gtk-4.0`
- GStreamer 1.20 или новее (проверено с 1.26.10) с typelib-файлами `Gst-1.0` и `GstApp-1.0` и наборами плагинов base, good, bad, ugly и libav.
  - ALT Linux: `gstreamer1.0`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `gst-plugins-ugly1.0`, `gst-libav`
  - Debian/Ubuntu: `gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-ugly`, `gstreamer1.0-libav`
- `gst-plugin-gtk4` (ALT Linux) или `gstreamer1.0-gtk4` (Debian/Ubuntu) рекомендуется для быстрого предпросмотра через `gtk4paintablesink`. Без него приложение использует резервный путь `appsink`.
- Рабочие кодировщики и парсеры GStreamer для выбранного формата вывода. Необходимые плагины зависят от выбранного видеокодека, аудиокодека и контейнера; `--diagnostics` и `--verify-encoders` показывают, что доступно в системе.
- Доступ к `/dev/video*` через V4L2. Пользователь обычно должен входить в группу `video`.
- Необязательное размытие фона: NumPy и один из вариантов — OpenCV с поддержкой ONNX DNN или ONNX Runtime. Включённая модель находится в `python/models/`. Если компоненты отсутствуют, приложение сообщает причину недоступности размытия; остальные функции продолжают работать.
- В опубликованном GitHub Release 0.3.0 пакеты собраны только для архитектуры `x86_64`. Установщик `install.sh` поддерживает архитектуры `x86_64` и `aarch64` при условии, что в релизе действительно опубликован соответствующий RPM.

### 6. Установка

Версия **0.3.0** опубликована в [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0). В релизе доступны пакеты для x86_64:

- [RPM-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-alt5.x86_64.rpm)
- [DEB-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder_0.3.0_amd64.deb)
- [Flatpak-пакет](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-x86_64.AppImage)

Удалённый репозиторий пакетов не предоставляется; пакеты также можно собрать из исходников, как описано в разделе [8. Сборка из исходников](#8-сборка-из-исходников).

#### Установка и обновление из GitHub Releases (ALT Linux)

В ALT Linux скрипт `install.sh` из ветки `main` скачивает RPM из последнего опубликованного GitHub Release, проверяет его и устанавливает через EPM. Для установки AppImage в домашний каталог пользователя без root с ярлыком в меню приложений и иконками hicolor используйте `curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --appimage`. Установщик — отдельный скрипт; он не входит в официальный каталог EPM Play и не требует его.

Установка или обновление одной командой:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Повторный запуск той же команды обновляет установленную старую версию до последнего опубликованного релиза. Если установленная версия уже актуальна, скрипт ничего не меняет; если установленная версия новее доступного релиза, автоматическое понижение версии не выполняется — скрипт запрашивает явное подтверждение (для неинтерактивного запуска требуется `--allow-downgrade`).

Требования установщика: ALT Linux; архитектура `x86_64` или `aarch64` при наличии соответствующего RPM в релизе (в релизе 0.3.0 опубликован только RPM для `x86_64`); утилиты `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` и `epm`. Для установки нужны права администратора через `sudo` или сеанс root.

Скрипт скачивает пакет во временный каталог, проверяет HTTP-статус и размер файла, а также SHA-256, если релиз публикует контрольную сумму в отдельном файле или описании. Если контрольная сумма отсутствует, скрипт предупреждает, что целостность пакета криптографически не проверялась; в релизе 0.3.0 опубликованного checksum-файла нет. Установка выполняется командой `epm install /путь/к/пакету.rpm`.

Дополнительные режимы установщика:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

`--version` показывает последнюю доступную версию, `--check` проверяет систему, выбранный пакет и его доступность без установки, `--help` показывает справку.

Чтобы установить RPM вручную, откройте [страницу последнего релиза](https://github.com/otetswoo/camera_recorder/releases/latest), скачайте `.rpm` для своей архитектуры и установите его с правами администратора:

```sh
sudo epm install ./camera-recorder-<версия>-alt<выпуск>.<архитектура>.rpm
```

В ALT Linux системные зависимости можно установить с правами администратора. Используйте `sudo`, если он настроен, или выполните ту же команду пакетного менеджера от root (например, после `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

Для размытия фона дополнительно установите `python3-module-numpy` и `python3-module-opencv`. RPM-пакет 0.3.2 объявляет эти зависимости, включает полный набор иконок hicolor (PNG 16/24/32/48/64/128/256 и масштабируемые SVG) и обновляет кэш иконок и базу desktop-файлов при установке и удалении.

Для Debian/Ubuntu установите перечисленные выше зависимости Python, GTK4 и GStreamer; для более быстрого предпросмотра установите `gstreamer1.0-gtk4`, а для размытия фона — `python3-numpy` и `python3-opencv`. Загруженный или локально собранный `.deb` устанавливайте через `apt` или `dpkg` с правами администратора. Пакет `.deb` рассчитан на указанные базовые зависимости и плагины GStreamer и не требует пакетов рабочего стола GNOME или KDE; в данной тестовой среде он не проверялся на Debian/Ubuntu.

Чтобы установить Flatpak-пакет из релиза или локальной сборки для текущего пользователя:

```sh
flatpak install --user dist/camera-recorder-0.3.2.flatpak
```

AppImage можно сделать исполняемым и запустить напрямую:

```sh
chmod +x camera-recorder-0.3.2-x86_64.AppImage
./camera-recorder-0.3.2-x86_64.AppImage
```

AppImage **не является полностью автономным**: он использует системный стек Python, PyGObject/GIR, GTK4 и GStreamer. Необходимые системные зависимости должны быть установлены на целевой машине; на минимальной системе без GTK4 используйте RPM, DEB или Flatpak.

### 7. Запуск и использование

Запуск установленного приложения из меню или командой `camera-recorder`. Для запуска непосредственно из дерева исходников:

```sh
cd python
python3 -m camera_recorder
```

Из корня репозитория эквивалентная команда — `PYTHONPATH=python python3 -m camera_recorder`.

Команды диагностики и самопроверки:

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

Команда `--reset-config` явно перезаписывает пользовательскую конфигурацию. Остальные перечисленные команды являются проверками или самопроверками; команды `--self-test` записывают тестовые файлы в указанный каталог вывода (параметр `--output-dir`). `--debug` включает более подробный журнал.

В графическом интерфейсе выберите камеру и при необходимости микрофон, откройте окно настроек для выбора профиля, разрешения, частоты кадров, формата входного потока, видео- и аудиопараметров, фокуса и размытия фона. Кнопка записи запускает и останавливает запись в выбранную папку. Клавиша `F11` переключает минималистичный режим окна, `Esc` возвращает обычный режим. Во время записи смена камеры, профиля или режима заблокирована.

Если OpenCV или ONNX Runtime не установлены в систему, поместите необязательные зависимости размытия в `python/.blur-deps` (например, командой `python3 -m pip install --target python/.blur-deps numpy opencv-python-headless onnxruntime`) или укажите `CAMERA_RECORDER_VENDOR` на каталог с ними. Приложение проверяет наличие включённой модели и сообщает причину, если размытие нельзя включить.

### 8. Сборка из исходников

Для сборки RPM, DEB и AppImage:

```sh
./python/scripts/build-all.sh
```

Скрипту нужны `rpmbuild`, `dpkg-deb`, Python 3 и исполняемый `appimagetool` (путь по умолчанию — `build/appimage-tools/appimagetool-x86_64.AppImage`; можно задать `APPIMAGETOOL`). Скрипт не устанавливает пакеты в систему. Артефакты создаются в `dist/` с именами на основе `<version>`, например `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` и `camera-recorder-<version>-x86_64.AppImage`.

DEB и AppImage включают необязательный каталог vendor только при наличии `python/.blur-deps`. AppImage использует системный стек Python/GTK/GStreamer и требует соответствующих зависимостей на целевой системе, как описано в разделе [6. Установка](#6-установка).

Для сборки Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

Скрипту нужны `flatpak` и runtime `org.gnome.Platform//48`; результат — `dist/camera-recorder-0.3.2.flatpak`. Sandbox Flatpak использует Wayland с резервным X11, сокет PulseAudio для микрофона, `--device=all` для V4L2 `/dev/video*` (отдельного V4L2-разрешения Flatpak нет) и `--filesystem=xdg-videos`. Camera Portal не используется GStreamer `v4l2src`; без `--device=all` или рабочего портала камера недоступна, и приложение сообщает об ошибке, а не завершается аварийно.

Для проверки исходников:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 python/scripts/check_repo.py
bash -n install.sh
```

Базовый набор включает unit-тесты определения зависимостей, классификации GDK backend (X11/Wayland/XWayland), деградации диагностики без GStreamer, миграции конфигурации, выбора аудиоисточников и установщика, а также интеграционные и GUI-тесты. Аппаратные тесты пропускаются, если не задан `CAMERA_RECORDER_HW=1`; GUI-тесты пропускаются при отсутствии графической сессии. Если `pytest` не установлен в систему, доступен локальный вариант:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI выполняет проверку синтаксиса, проверку структуры репозитория, `bash -n install.sh`, `pytest` и headless GUI-сеанс на Ubuntu с GTK4, GStreamer и pytest. Недоступное оборудование отмечается как пропущенное и никогда не заменяется синтетическим успехом.

### 9. Настройки и конфигурация

Окно настроек содержит параметры камеры, записи, звука, фокуса, размытия и приложения:

- **Профили:**
  - **Минимальный** — минимальное разрешение, поддерживаемое камерой, целевая частота 12 кадров/с и низкий битрейт (220 кбит/с); автоматический выбор кодека даёт H.264.
  - **Стандарт** — ориентировочно 1280×720 при 25 кадрах/с и битрейте 1200 кбит/с; автоматический выбор кодека даёт H.264.
  - **Высокое качество** — до 1920×1080 при 30 кадрах/с и битрейте 4000 кбит/с; автоматический выбор предпочитает H.265/HEVC, если доступен рабочий кодировщик.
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

### 10. Известные ограничения

- В опубликованном GitHub Release 0.3.0 содержатся пакеты только для x86_64; другие архитектуры и дистрибутивы этими файлами не охвачены. Установщик `install.sh` не сможет установить пакет на архитектуру, для которой RPM в релизе отсутствует.
- В релизе 0.3.0 нет опубликованного файла контрольных сумм; установщик предупреждает, что целостность пакета не проверялась криптографически.
- Нативные Xorg (без XWayland), KDE Plasma, XFCE4 и ALT Education 11.2 не проверялись в доступной тестовой среде. Совместимость учитывается в коде и метаданных пакетов, но остаётся непроверенной до испытаний на целевых машинах.
- Визуальная проверка размытия фона с человеком в кадре не проводилась.
- Фактическое перетаскивание минималистичного окна мышью в GNOME Wayland не автоматизировано; модульные тесты проверяют предикат и вызов `Gdk.Toplevel.begin_move`. Ручное изменение размера окна во всех адаптивных диапазонах и состояние `tiny` не проверялись мышью; внешние углы окна зависят от композитора.
- 4:3 и смена соотношения сторон реальных камер проверялись только модульными тестами в среде подготовки; доступный поток камеры — 16:9.
- Требуют проверки на целевом оборудовании: общая совместимость камер, длительные записи, переподключение USB, отключение микрофона и синхронизация A/V.
- RPM-пакет использует системные NumPy и OpenCV для размытия и объявляет их в зависимостях; при их отсутствии в репозитории дистрибутива установка пакета может потребовать установки этих зависимостей. DEB/AppImage/Flatpak включают необязательные vendor-зависимости только в том случае, если они присутствуют при сборке.
- AppImage зависит от системных GTK4/GStreamer/PyGObject typelib и не является полностью автономным. Flatpak использует широкое `--device=all`, так как путь Camera Portal недоступен для GStreamer `v4l2src`.
- Полная юридическая экспертиза лицензий зависимостей не проводилась; сведения в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) основаны на метаданных пакетов и первоисточников.

### 11. Устранение распространённых проблем

- **Не запускается графический интерфейс или сообщается об отсутствии зависимости.** Запустите `python3 -m camera_recorder --diagnostics`: команда работает без GUI и показывает, каких компонентов не хватает, с подсказками по пакетам. Для GUI нужны PyGObject, runtime GTK4 **и** typelib `Gtk-4.0`/`Gdk-4.0`, GStreamer с typelib `Gst-1.0`/`GstApp-1.0`. На ALT Linux обычно требуются `python3-module-pygobject3`, `libgtk4`, `libgtk4-gir`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir` и наборы плагинов GStreamer из раздела [5. Требования и поддерживаемые платформы](#5-требования-и-поддерживаемые-платформы).
- **Камера не найдена или недоступна.** Проверьте `python3 -m camera_recorder --list-devices`, наличие `/dev/video*` и членство пользователя в группе `video`. В Flatpak камера доступна только благодаря широкому разрешению `--device=all`, поскольку GStreamer `v4l2src` не использует Camera Portal.
- **Нет предпросмотра или работает медленный резервный режим.** Установите пакет `gst-plugin-gtk4` (ALT Linux) или `gstreamer1.0-gtk4` (Debian/Ubuntu) для `gtk4paintablesink`. Без него приложение использует `appsink` и продолжает работать.
- **Не удаётся выбрать видео- или аудиокодек.** Выполните `python3 -m camera_recorder --diagnostics` и `--verify-encoders`: они показывают установленные кодировщики, парсеры и муксеры. AV1, VP9 и Opus зависят от плагинов GStreamer и могут отсутствовать; несовместимые сочетания не принимаются.
- **Размытие фона недоступно.** Установите NumPy и OpenCV (`python3-module-numpy`, `python3-module-opencv` в ALT Linux) или ONNX Runtime, либо укажите каталог с локальными зависимостями через `CAMERA_RECORDER_VENDOR` / `python/.blur-deps`. Приложение сообщает причину недоступности; остальные функции работают. Сохранённая настройка размытия при этом не сбрасывается.
- **Запись не завершилась или файл не найден.** Проверьте права на папку вывода и свободное место, запустите приложение с `--debug` для подробного журнала. Незавершённые файлы имеют расширение `.part` и не считаются успешно записанными MP4.
- **Нужно сбросить настройки.** Выполните `python3 -m camera_recorder --reset-config`; команда явно перезаписывает файл конфигурации значениями по умолчанию.
- **AppImage не запускается на минимальной системе.** AppImage не содержит GTK4, GStreamer и PyGObject; установите системные зависимости из раздела 5 или используйте RPM, DEB или Flatpak.

### 12. Участие в разработке

Правила разработки, требования к стилю, тестированию и лицензированию описаны в [CONTRIBUTING.md](CONTRIBUTING.md). Для сообщений об уязвимостях используйте [SECURITY.md](SECURITY.md), а не публичные issues.

Перед отправкой изменений выполните проверки из раздела [8. Сборка из исходников](#8-сборка-из-исходников). Аппаратные тесты требуют реальных камер и микрофонов и запускаются только с `CAMERA_RECORDER_HW=1`; недоступное оборудование должно пропускаться, а не заменяться синтетическим успехом. Для изменений поведения добавляйте или обновляйте unit-, GUI- или integration-тесты, обновляйте [CHANGELOG.md](CHANGELOG.md) и при необходимости [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Не добавляйте в репозиторий записи с камеры, кадры, логи, кэши, локальные окружения, собранные пакеты и секреты.

Документация для разработчиков:

- [python/README.md](python/README.md) — заметки разработчика
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — архитектура
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — отчёт о проверке 0.2.4
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — отчёт 0.2.3
- [python/docs/research-blur-segmentation.md](python/docs/research-blur-segmentation.md) — исследование размытия фона
- [python/packaging/flatpak/README.md](python/packaging/flatpak/README.md) — сборка и ограничения Flatpak

### 13. Лицензия

Собственный исходный код Camera Recorder распространяется под **GNU GPL v3.0 only** (SPDX: `GPL-3.0-only`). Полный официальный текст лицензии находится в [LICENSE](LICENSE). Автор проекта: Vladimir Kalyuzhin.

Включённая модель MediaPipe Selfie Segmentation распространяется под собственной лицензией Apache-2.0; см. [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). Сторонние библиотеки, инструменты, модели и необязательные Python-пакеты перечислены с источниками, версиями, лицензиями и примечаниями о поставке в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Системные библиотеки, такие как GTK, GStreamer и PyGObject, не входят в исходный репозиторий или RPM; необязательные Python-колёса, включаемые в DEB/AppImage/Flatpak, сохраняют собственные лицензии. Уведомления обобщают метаданные и не заменяют полные тексты лицензий upstream; метаданные лицензий и исходные URL следует перепроверять при обновлении зависимостей или версии модели.

### 14. Ссылки на Issues и Releases

- [GitHub Issues](https://github.com/otetswoo/camera_recorder/issues) — сообщения об ошибках и предложения.
- [Политика безопасности](SECURITY.md) — приватное сообщение об уязвимостях.
- [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases) — опубликованные версии и пакеты.
- [Release 0.3.0](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0) — текущий опубликованный выпуск.
- [CHANGELOG.md](CHANGELOG.md) — история изменений.
- [CONTRIBUTING.md](CONTRIBUTING.md) — правила участия в разработке.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — уведомления о сторонних компонентах.

---

## English version

### 1. Project name

**Camera Recorder** — a webcam preview and video recording application for Linux.

The current source version is **0.3.2**. Project repository: <https://github.com/otetswoo/camera_recorder>.

### 2. Short description

Camera Recorder is written in Python 3 with PyGObject, uses GTK4 for the interface and GStreamer for capture, preview and recording. The application lets you select a camera and mode, record video with optional audio through PulseAudio, PipeWire (via its Pulse compatibility layer) or ALSA, control focus through V4L2 and apply optional background blur using the bundled ONNX model.

The project is distributed under **GNU GPL v3.0 only** (`GPL-3.0-only`); the bundled MediaPipe Selfie Segmentation model is distributed under Apache-2.0. The version history is in [CHANGELOG.md](CHANGELOG.md).

### 3. Key features

- V4L2 camera discovery through sysfs and GStreamer, with stable device IDs based on VID/PID/serial data when available and no hard-coded `/dev/videoN` paths.
- Camera switching and enumeration of supported video modes. Resolution, frame rate and input format (for example YUYV or MJPG) can be selected from the camera's reported capabilities; custom width/height is validated against the same mode list.
- Three recording profiles — **Minimal**, **Standard** and **High quality** — plus manual overrides for resolution, frame rate, input format, video codec, video bitrate, container, audio codec, audio bitrate, encoder, microphone and output folder.
- Optional audio recording from a selected microphone, with 0–200 % gain and a level display. PulseAudio, PipeWire through its Pulse compatibility layer and ALSA sources are supported through GStreamer.
- Preview through `gtk4paintablesink`, with an `appsink` fallback when the GStreamer GTK4 sink is unavailable.
- V4L2 autofocus and manual focus controls on cameras that expose them; unsupported controls are disabled and the reason is shown.
- Optional background blur using the bundled MediaPipe Selfie Segmentation ONNX model with OpenCV DNN or ONNX Runtime. The saved preference is kept even when the components are temporarily unavailable.
- Inline stream-information block in the top-right corner of the preview area. The **Show stream information** switch in Settings controls this existing block; no separate window or application is created.
- Minimalist window mode (`F11` to toggle, `Esc` to leave), adaptive interface states based on the available width and height, and free window resizing without artificial limits tied to the camera resolution.
- Per-camera settings stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`).
- Diagnostics and self-tests work without a GUI and report missing components with package hints: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest`; self-tests accept `--with-audio`.

## Screenshots

### Main window
![Camera Recorder main window](docs/images/camera-recorder-main.png)

### Settings
![Camera Recorder settings](docs/images/camera-recorder-settings.png)

### Usage examples

Examples of command-line checks when running from the source tree:

```sh
PYTHONPATH=python python3 -m camera_recorder --version
PYTHONPATH=python python3 -m camera_recorder --diagnostics
PYTHONPATH=python python3 -m camera_recorder --list-devices
PYTHONPATH=python python3 -m camera_recorder --self-test --test-source --seconds 3
```

For an installed package or the application launched from the menu, use the normal `camera-recorder` command without the `PYTHONPATH` prefix.

### 5. Requirements and supported platforms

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

Environment requirements:

- Python 3.10 or newer (verified with Python 3.12.13) and PyGObject.
- GTK4 runtime **and** the `Gtk-4.0`/`Gdk-4.0` GObject Introspection typelibs. The GTK4 runtime library alone is not sufficient.
  - ALT Linux: `libgtk4`, `libgtk4-gir`
  - Debian/Ubuntu: `gir1.2-gtk-4.0`
- GStreamer 1.20 or newer (verified with 1.26.10) with the `Gst-1.0` and `GstApp-1.0` typelibs and base, good, bad, ugly and libav plugin sets.
  - ALT Linux: `gstreamer1.0`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `gst-plugins-ugly1.0`, `gst-libav`
  - Debian/Ubuntu: `gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-ugly`, `gstreamer1.0-libav`
- `gst-plugin-gtk4` (ALT Linux) or `gstreamer1.0-gtk4` (Debian/Ubuntu) is recommended for the faster `gtk4paintablesink` preview path. Without it, the application uses the `appsink` fallback.
- Working GStreamer encoders and parsers for the selected output format. The required plugins depend on the chosen video codec, audio codec and container; `--diagnostics` and `--verify-encoders` show what is available on the system.
- V4L2 access to `/dev/video*`. The user normally needs membership in the `video` group.
- Optional background blur: NumPy and either OpenCV (with ONNX DNN support) or ONNX Runtime. The bundled model is in `python/models/`. If these components are missing, the application reports why blur is unavailable; other functions continue to work.
- The published GitHub Release 0.3.0 contains packages for architecture `x86_64` only. The `install.sh` installer supports `x86_64` and `aarch64` provided that the release actually publishes a matching RPM.

### 6. Installation

Version **0.3.0** is published in [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0). The release provides x86_64 packages:

- [RPM package](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-alt5.x86_64.rpm)
- [DEB package](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder_0.3.0_amd64.deb)
- [Flatpak bundle](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/0.3.0/camera-recorder-0.3.0-x86_64.AppImage)

No remote package repository is provided; packages can also be built from the source tree as described in [8. Building from source](#8-building-from-source).

#### Installing and updating from GitHub Releases (ALT Linux)

On ALT Linux, `install.sh` from the `main` branch downloads the RPM from the latest published GitHub Release, checks it and installs it with EPM. The installer is a standalone script; it is not part of the official EPM Play catalog and does not require it.

Install or update with one command:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Running the same command again updates an installed older version to the latest published release. If the installed version is already current, the script makes no changes; if the installed version is newer than the latest release, the script does not downgrade automatically and asks for explicit confirmation (or requires `--allow-downgrade` in non-interactive use).

Installer requirements: ALT Linux; architecture `x86_64` or `aarch64` with a matching RPM published in the release (release 0.3.0 publishes an `x86_64` RPM only); utilities `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` and `epm`. Installing requires administrator rights via `sudo` or a root session.

The script downloads the package to a temporary directory, verifies the HTTP status and file size, and checks the SHA-256 checksum when the release publishes one in a separate file or in the release description. If no checksum is available, it warns that the package integrity was not verified cryptographically; release 0.3.0 has no published checksum file. The package is installed with `epm install /path/to/package.rpm`.

Additional installer modes:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

`--version` prints the latest available version, `--check` verifies the system, the selected package and its availability without installing, and `--help` shows usage.

To install an RPM manually, open the [latest release page](https://github.com/otetswoo/camera_recorder/releases/latest), download the `.rpm` file for your architecture and install it with administrator rights:

```sh
sudo epm install ./camera-recorder-<version>-alt<release>.<arch>.rpm
```

On ALT Linux, install the system dependencies as administrator. Use `sudo` if it is configured, or run the same package-manager command as root (for example after `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

For background blur, also install `python3-module-numpy` and `python3-module-opencv`. The 0.3.2 RPM declares these dependencies, includes the full hicolor icon set (PNG 16/24/32/48/64/128/256 and scalable SVG) and updates the icon cache and desktop database on installation and removal.

For Debian/Ubuntu, install the Python, GTK4 and GStreamer dependencies listed above; install `gstreamer1.0-gtk4` for the faster preview path and `python3-numpy`/`python3-opencv` if you want background blur. Install the downloaded or locally built `.deb` with `apt` or `dpkg` using administrator rights. The `.deb` package targets these base/GStreamer dependencies and does not require a GNOME or KDE desktop package; it has not been verified on a Debian/Ubuntu system in this test environment.

To install the Flatpak bundle from the release or a local build for the current user:

```sh
flatpak install --user dist/camera-recorder-0.3.2.flatpak
```

An AppImage can be made executable and started directly:

```sh
chmod +x camera-recorder-0.3.2-x86_64.AppImage
./camera-recorder-0.3.2-x86_64.AppImage
```

The AppImage is **not fully self-contained**: it uses the system Python, PyGObject/GIR typelibs, GTK4 and GStreamer stack. The required system dependencies must be installed on the target machine; on a minimal system without GTK4, use the RPM, DEB or Flatpak instead.

### 7. Running and usage

Start the installed application from the menu or with `camera-recorder`. To run directly from the source tree:

```sh
cd python
python3 -m camera_recorder
```

From the repository root, `PYTHONPATH=python python3 -m camera_recorder` is equivalent.

Diagnostics and self-test commands:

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

`--reset-config` explicitly overwrites the user configuration. The remaining listed commands are checks or self-tests; the `--self-test` commands write their test recordings to the selected output directory (`--output-dir`). `--debug` enables more detailed logging.

In the graphical interface, select a camera and optionally a microphone, then open Settings to choose the profile, resolution, frame rate, input format, video and audio parameters, focus and background blur. The record button starts and stops recording to the selected folder. `F11` toggles the minimalist window mode, and `Esc` returns to the normal mode. Changing the camera, profile or mode is blocked during recording.

If OpenCV or ONNX Runtime is not installed system-wide, place optional blur dependencies in `python/.blur-deps` (for example with `python3 -m pip install --target python/.blur-deps numpy opencv-python-headless onnxruntime`) or set `CAMERA_RECORDER_VENDOR` to a directory containing them. The application checks for the bundled model and reports the reason if blur cannot be enabled.

### 8. Building from source

To build RPM, DEB and AppImage:

```sh
./python/scripts/build-all.sh
```

The script needs `rpmbuild`, `dpkg-deb`, Python 3 and an executable `appimagetool` (default path `build/appimage-tools/appimagetool-x86_64.AppImage`; override with `APPIMAGETOOL`). It does not install packages into the system. Artifacts are written to `dist/` with names based on `<version>`, for example `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` and `camera-recorder-<version>-x86_64.AppImage`.

DEB and AppImage include the optional vendor directory only when `python/.blur-deps` exists. The AppImage uses the system Python/GTK/GStreamer stack and therefore requires those dependencies on the target system, as described in [6. Installation](#6-installation).

To build Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

The script needs `flatpak` and the `org.gnome.Platform//48` runtime and writes `dist/camera-recorder-0.3.2.flatpak`. The Flatpak sandbox uses Wayland with X11 fallback, the PulseAudio socket for the microphone, `--device=all` for V4L2 `/dev/video*` (Flatpak has no separate V4L2 permission) and `--filesystem=xdg-videos`. Camera portal access is not used by GStreamer `v4l2src`; without `--device=all` or a working portal, camera access is unavailable and the application reports an error instead of crashing.

To check the source tree:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 python/scripts/check_repo.py
bash -n install.sh
```

The default suite contains unit tests for dependency detection, GDK backend classification (X11/Wayland/XWayland), diagnostics degradation without GStreamer, configuration migration, audio source selection and the installer, plus integration and GUI tests. Hardware tests are skipped unless `CAMERA_RECORDER_HW=1` is set; GUI tests are skipped when no graphical session is available. If `pytest` is not installed system-wide, the project-local fallback is:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI runs syntax checks, repository structure checks, `bash -n install.sh`, `pytest` and a headless GUI test session on Ubuntu with GTK4, GStreamer and pytest dependencies. Unavailable hardware is reported as skipped, never as a synthetic pass.

### 9. Settings and configuration

The Settings window contains camera, recording, audio, focus, blur and application options:

- **Profiles:**
  - **Minimal** — smallest resolution supported by the camera, target 12 fps and low bitrate (220 kbps); automatic codec selection resolves to H.264.
  - **Standard** — target around 1280×720 at 25 fps and 1200 kbps; automatic codec selection resolves to H.264.
  - **High quality** — up to 1920×1080 at 30 fps and 4000 kbps; automatic codec selection prefers H.265/HEVC when a working encoder is available.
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

Settings are stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`). The schema is version 2, writes are atomic through a temporary file, and per-camera profiles and focus values are keyed by the camera's stable ID. `--reset-config` is the explicit way to reset them.

### 10. Known limitations

- The published GitHub Release 0.3.0 contains x86_64 packages only; other architectures and distributions are not covered by those assets. The `install.sh` installer cannot install on an architecture for which the release has no RPM.
- Release 0.3.0 has no published checksum file; the installer warns that package integrity was not verified cryptographically.
- Native Xorg (without XWayland), KDE Plasma, XFCE4 and ALT Education 11.2 are not verified in the available test environment. Their compatibility is addressed in the source and package metadata, but they remain untested until tested on target machines.
- Visual background-blur verification with a person in frame has not been performed.
- Actual mouse dragging of the minimalist window in GNOME Wayland is not automated; unit tests cover the `Gdk.Toplevel.begin_move` predicate and call path. Manual resizing across all adaptive ranges and the `tiny` state were not tested with a mouse; outer window corners depend on the compositor.
- 4:3 and aspect-ratio changes on real cameras were verified only by unit tests in the preparation environment; the available camera stream is 16:9.
- Generic camera compatibility, long recordings, USB reconnection, microphone hot-unplug and A/V synchronization require validation on target hardware.
- The RPM package uses system NumPy and OpenCV for background blur and declares them as dependencies; if they are unavailable in the distribution repositories, installing the package may require installing those dependencies. DEB/AppImage/Flatpak include optional vendor dependencies only when they are present during the build.
- The AppImage relies on system GTK4/GStreamer/PyGObject typelibs and is not a fully self-contained bundle. Flatpak camera access uses broad `--device=all` because a V4L2 portal path is not available to GStreamer `v4l2src`.
- A complete legal review of dependency licenses has not been performed; [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) is based on package metadata and upstream sources.

### 11. Troubleshooting

- **The GUI does not start or reports a missing dependency.** Run `python3 -m camera_recorder --diagnostics`: it works without a GUI and reports missing components with package hints. The GUI requires PyGObject, the GTK4 runtime **and** the `Gtk-4.0`/`Gdk-4.0` typelibs, and GStreamer with the `Gst-1.0`/`GstApp-1.0` typelibs. On ALT Linux this normally means `python3-module-pygobject3`, `libgtk4`, `libgtk4-gir`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir` and the GStreamer plugin sets listed in [5. Requirements and supported platforms](#5-requirements-and-supported-platforms).
- **The camera is not found or is unavailable.** Check `python3 -m camera_recorder --list-devices`, the presence of `/dev/video*` and membership in the `video` group. In Flatpak the camera is accessible only through the broad `--device=all` permission, because GStreamer `v4l2src` does not use Camera Portal.
- **There is no preview or the slow fallback path is used.** Install `gst-plugin-gtk4` (ALT Linux) or `gstreamer1.0-gtk4` (Debian/Ubuntu) for `gtk4paintablesink`. Without it, the application uses `appsink` and continues to work.
- **A video or audio codec cannot be selected.** Run `python3 -m camera_recorder --diagnostics` and `--verify-encoders`: they show the installed encoders, parsers and muxers. AV1, VP9 and Opus depend on GStreamer plugins and may be unavailable; incompatible combinations are not accepted.
- **Background blur is unavailable.** Install NumPy and OpenCV (`python3-module-numpy`, `python3-module-opencv` on ALT Linux) or ONNX Runtime, or point `CAMERA_RECORDER_VENDOR` / `python/.blur-deps` to local dependencies. The application reports the reason; other functions continue to work. The saved blur preference is not reset.
- **The recording did not finish or the file is missing.** Check write permissions and free space in the output folder and run the application with `--debug` for detailed logs. Unfinished files have the `.part` extension and are not presented as successfully recorded MP4 files.
- **Settings need to be reset.** Run `python3 -m camera_recorder --reset-config`; the command explicitly overwrites the configuration file with defaults.
- **The AppImage does not start on a minimal system.** The AppImage does not bundle GTK4, GStreamer or PyGObject; install the system dependencies from section 5 or use RPM, DEB or Flatpak.

### 12. Contributing

Development rules, style, testing and licensing requirements are described in [CONTRIBUTING.md](CONTRIBUTING.md). For vulnerability reports, use [SECURITY.md](SECURITY.md) instead of public issues.

Run the checks from [8. Building from source](#8-building-from-source) before submitting changes. Hardware tests require real cameras and microphones and run only with `CAMERA_RECORDER_HW=1`; unavailable hardware must be skipped, never replaced by a synthetic pass. For behavior changes, add or update unit, GUI or integration tests, update [CHANGELOG.md](CHANGELOG.md) and update [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) when needed. Do not commit camera recordings, frames, logs, caches, virtual environments, built packages or secrets.

Developer documentation:

- [python/README.md](python/README.md) — developer notes
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — architecture
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — 0.2.4 verification report
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — 0.2.3 report
- [python/docs/research-blur-segmentation.md](python/docs/research-blur-segmentation.md) — background blur research
- [python/packaging/flatpak/README.md](python/packaging/flatpak/README.md) — Flatpak build and limitations

### 13. License

Camera Recorder's own source code is licensed under **GNU GPL v3.0 only** (SPDX: `GPL-3.0-only`). The full official license text is in [LICENSE](LICENSE). Project author: Vladimir Kalyuzhin.

The bundled MediaPipe Selfie Segmentation model remains under its own license, Apache-2.0; see [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt). Third-party libraries, tools, models and optional Python packages are listed with sources, versions, licenses and distribution notes in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). System libraries such as GTK, GStreamer and PyGObject are not bundled in the source repository or in the RPM; optional Python wheels bundled into DEB/AppImage/Flatpak retain their own licenses. The notices summarize metadata and do not replace the complete upstream license texts; license metadata and source URLs should be rechecked when dependencies or model versions change.

### 14. Issues and Releases links

- [GitHub Issues](https://github.com/otetswoo/camera_recorder/issues) — bug reports and feature requests.
- [Security policy](SECURITY.md) — private vulnerability reporting.
- [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases) — published versions and packages.
- [Release 0.3.0](https://github.com/otetswoo/camera_recorder/releases/tag/0.3.0) — current published release.
- [CHANGELOG.md](CHANGELOG.md) — version history.
- [CONTRIBUTING.md](CONTRIBUTING.md) — contribution rules.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — third-party notices.
