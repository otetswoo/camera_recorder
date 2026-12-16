# Camera Recorder

Camera Recorder — приложение для Linux для предпросмотра веб-камеры, записи MP4-видео
(H.264/HEVC) со звуком AAC и управления фокусом через V4L2. Интерфейс построен на GTK4,
обработка медиа — на GStreamer, реализация — Python 3 с PyGObject.

Приложение использует стандартные API GTK4/GDK и рассчитано на GNOME, KDE Plasma и XFCE4
в сессиях X11 и Wayland. Backend выбирает GDK автоматически; приложение никогда не задаёт
`GDK_BACKEND`.

Проверенная в этом репозитории среда — **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**;
поведение X11 проверялось только через XWayland при внешне заданном X11-backend со стороны
тестового стенда. Нативные Xorg, KDE Plasma, XFCE4 и ALT Education 11.2 в тестовой среде
отсутствовали и остаются непроверенными. Подробная матрица совместимости и результаты —
в `build-logs/xfce-kde-gnome-compatibility-report.md`.

Текущая версия исходников: **0.2.5**. См. [CHANGELOG.md](CHANGELOG.md) и
[README.md](README.md) (английская версия).

## Возможности

- обнаружение V4L2-камер через sysfs и GStreamer; устойчивые ID по VID/PID/serial, если они
  доступны, без жёсткой привязки к `/dev/videoN`;
- переключение камер и перечисление поддерживаемых видеорежимов, профили качества, запись
  H.264/HEVC в MP4;
- необязательная запись звука (AAC) с выбранного микрофона, усиление 0–200 % и индикатор
  уровня; поддерживаются PulseAudio, PipeWire (совместимость Pulse) и ALSA через GStreamer;
- предпросмотр через `gtk4paintablesink` с резервным путём `appsink`;
- автофокус и ручной фокус V4L2 через фоновый поток с проверкой поколений и тайм-аутами;
- минималистичный режим (F11, выход по Esc), адаптивные элементы управления и размер окна
  для 16:9, 4:3 и других поддерживаемых соотношений сторон;
- необязательное размытие фона с включённой моделью MediaPipe Selfie Segmentation ONNX через
  OpenCV DNN или ONNX Runtime;
- сохранение настроек по камере в `$XDG_CONFIG_HOME/camera-recorder/config.json`;
- диагностика: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`,
  `--gui-selftest`; для self-test доступен `--with-audio`. Диагностика работает без GUI и
  сообщает об отсутствующих компонентах с названиями пакетов для ALT и Debian/Ubuntu.

## Скриншоты

Подходящих скриншотов интерфейса без персональных данных в репозитории нет. Интерфейс
проверяется GUI self-test; кадры с камер и тестовые записи в публичное дерево исходников не
включены.

## Поддерживаемые камеры и функции

На целевой платформе с двумя USB-камерами проверены следующие функции:

| Функция | Проверенное состояние |
|---|---|
| Обнаружение и переключение камер | Проверено на двух USB-камерах V4L2 |
| Предпросмотр и запись | MP4 H.264/HEVC, включая запись со звуком |
| Звук | Запись AAC с USB- и встроенным микрофоном |
| Фокус | Автофокус и ручной фокус V4L2 на одной камере; вторая камера без управления фокусом |
| Размытие фона | Предпросмотр и запись с включённой моделью ONNX |
| Минималистичный режим и адаптивная компоновка | Проверены GUI self-test; перетаскивание мышью — только модульными тестами |

Ожидается, что общие V4L2/UVC-камеры будут работать, но подтверждены только две тестовые
камеры. Модели камер, серийные номера и пути устройств конкретной машины не публикуются.

## Технологический стек

- Python 3.12 (минимальная поддерживаемая версия — Python 3.10), PyGObject 3.50
- GTK 4.20 (минимальная поддерживаемая версия GTK — 4.0; для `Gtk.FileDialog` есть резервный
  `Gtk.FileChooserNative`), GStreamer 1.26
- V4L2 ioctl через Python `ctypes`/`fcntl`
- источники звука PulseAudio/PipeWire и ALSA, кодирование AAC и `mp4mux` в GStreamer
- необязательный стек размытия: NumPy, OpenCV (DNN) и/или ONNX Runtime
- включённая модель: MediaPipe Selfie Segmentation ONNX, Apache-2.0

## Системные требования

- Проверенная среда: **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**
- Python 3.10+ с PyGObject (`python3-module-pygobject3` в ALT, `python3-gi` в Debian/Ubuntu)
  и typelib-файлами GObject Introspection
- GTK4 runtime **и** typelib `Gtk-4.0`/`Gdk-4.0` (`libgtk4-gir` в ALT, `gir1.2-gtk-4.0` в
  Debian/Ubuntu). Одной библиотеки GTK4 runtime недостаточно.
- GStreamer 1.20+ (проверено с 1.26.10) с typelib `Gst-1.0` и `GstApp-1.0`
  (`libgstreamer1.0-gir` и `libgst-plugins1.0-gir` в ALT;
  `gir1.2-gstreamer-1.0` и `gir1.2-gst-plugins-base-1.0` в Debian/Ubuntu), плагинами
  base, good, bad, ugly и libav, а также `gst-plugin-gtk4` для `gtk4paintablesink`
- кодировщики H.264/HEVC, доступные в GStreamer (программные и/или VA-API)
- доступ к `/dev/video*` через V4L2; пользователь обычно должен входить в группу `video`
- необязательно: NumPy и OpenCV (или ONNX Runtime) для размытия фона

## Установка в ALT Linux

Удалённого репозитория пакетов и опубликованного релиза пока нет. Установите системные
зависимости средствами ALT:

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

Для размытия фона дополнительно установите `python3-module-numpy` и `python3-module-opencv`.
После локальной сборки пакета установите RPM штатным пакетным менеджером ALT (`epm` или
`apt-get`) либо установите Flatpak-пакет командой `flatpak install --user <bundle>`. RPM и
DEB, собранные при подготовке, распаковывались и проверялись, но не устанавливались в
систему.

DEB-пакет для Debian/Ubuntu зависит от `python3`, `python3-gi`, `gir1.2-gtk-4.0`,
`gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0` и плагинов GStreamer
base/good/bad/ugly/libav; зависимостей от GNOME или KDE нет. `gstreamer1.0-gtk4` рекомендуется
для быстрого предпросмотра; без него используется резервный `appsink`.

## Запуск из исходников

```sh
cd python
python3 -m camera_recorder
```

Полезные команды:

```sh
python3 -m camera_recorder --version
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
```

Если OpenCV/ONNX Runtime не установлены в систему, поместите необязательные зависимости для
размытия в `python/.blur-deps` (например, `python3 -m pip install --target .blur-deps numpy
opencv-python-headless onnxruntime`) или задайте `CAMERA_RECORDER_VENDOR`. Приложение
проверяет наличие включённой модели и сообщает причину недоступности размытия.

## Сборка

RPM, DEB и AppImage:

```sh
./python/scripts/build-all.sh
```

Скрипту нужны `rpmbuild`, `dpkg-deb`, Python 3 и исполняемый `appimagetool`
(путь по умолчанию: `build/appimage-tools/appimagetool-x86_64.AppImage`; можно задать
`APPIMAGETOOL`). Он не устанавливает пакеты в систему. Артефакты создаются в `dist/`:

- `camera-recorder-0.2.5-alt1.x86_64.rpm`
- `camera-recorder_0.2.5_amd64.deb`
- `camera-recorder-0.2.5-x86_64.AppImage`

DEB и AppImage включают необязательный каталог vendor, если существует `python/.blur-deps`.
AppImage сознательно не включает GTK4, PyGObject/GIR и GStreamer: он использует системный
стек Python/GTK/GStreamer, поэтому зависимости должны быть установлены на целевой системе
(см. сообщение preflight и диагностику). Это исключает конфликты ABI с GDK backend и
плагинами GStreamer хоста, но AppImage не является полностью автономным на минимальной
системе без GTK4; там используйте RPM/DEB или Flatpak.

Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

Скрипту нужны `flatpak` и runtime `org.gnome.Platform//48`. Результат —
`dist/camera-recorder-0.2.5.flatpak`. Sandbox использует Wayland с резервным X11, сокет
PulseAudio для микрофона, `--device=all` для V4L2 `/dev/video*` (отдельного V4L2-разрешения
Flatpak нет) и `--filesystem=xdg-videos`. Camera Portal не используется GStreamer `v4l2src`;
без `--device=all` или рабочего портала камера недоступна, и приложение сообщает об ошибке,
не завершаясь аварийно.

## Тестирование

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

Базовый набор включает unit-тесты определения зависимостей, классификации GDK backend
(X11/Wayland/XWayland), деградации диагностики без GStreamer и фабрики аудиоисточников.
Аппаратные и GUI-проверки остаются явными и не подменяют недоступное оборудование успехом.

Обычный набор тестов пропускает аппаратные тесты, если не задан `CAMERA_RECORDER_HW=1`.
GUI-тесты также пропускаются при отсутствии графической сессии. Если `pytest` не установлен
в систему, доступен локальный вариант:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI выполняет проверку синтаксиса, проверку структуры репозитория, pytest и headless GUI-сеанс
на Ubuntu с GTK4, GStreamer и pytest. Аппаратные функции не подменяются синтетическим
успехом: при отсутствии оборудования тесты честно пропускаются.

## Ограничения и известные проблемы

- Версия 0.2.5 не объявлена окончательным релизом. Визуальная проверка размытия фона с
  человеком в кадре не выполнялась.
- Нативные Xorg (без XWayland), KDE Plasma, XFCE4 и ALT Education 11.2 не установлены в
  тестовой среде. Совместимость учтена в коде и метаданных пакетов, но эти комбинации
  остаются непроверенными до испытаний на целевых машинах.
- Фактическое перетаскивание минималистичного окна мышью в GNOME Wayland не автоматизировано;
  модульные тесты проверяют предикат и вызов `Gdk.Toplevel.begin_move`.
- 4:3 и смена соотношения сторон реальных камер проверены только модульными тестами;
  доступный в окружении поток камеры — 16:9.
- Ручное изменение размера окна во всех адаптивных диапазонах и состояние `tiny` не проверены
  мышью. Внешние углы окна зависят от композитора.
- Автоскрытие панели и режим «Заполнить» не реализованы.
- RPM рассчитывает на системные NumPy/OpenCV для размытия; в окружении подготовки эти
  пакеты не были установлены в систему.
- Требуют проверки на целевом оборудовании: общая совместимость камер, длительные записи,
  переподключение USB, отключение микрофона и синхронизация A/V.
- AppImage зависит от системных GTK4/GStreamer/PyGObject typelib и не является полностью
  автономным. Flatpak использует широкое `--device=all`, так как путь Camera Portal недоступен
  для GStreamer `v4l2src`.

## Лицензия

Собственный исходный код Camera Recorder распространяется под **GNU GPL v3.0 only**
(SPDX: `GPL-3.0-only`). Полный официальный текст лицензии — в [LICENSE](LICENSE).
Автор проекта: Vladimir Kalyuzhin. Включённая модель MediaPipe Selfie Segmentation
распространяется под Apache-2.0; полный текст — в `LICENSES/Apache-2.0.txt`.

## Сторонние компоненты

Сторонние библиотеки, инструменты и включённая модель ONNX перечислены с версиями,
лицензиями, источниками и статусом поставки в [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Системные библиотеки (GTK, GStreamer, PyGObject) не входят в исходный репозиторий или RPM.
Необязательные Python-пакеты, включаемые в DEB/AppImage/Flatpak, сохраняют собственные
лицензии.

## Документация и обратная связь

- [README.md](README.md) — английский README
- [python/README.md](python/README.md) — заметки разработчика
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — архитектура
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — отчёт о проверке 0.2.4
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — отчёт 0.2.3
- [CHANGELOG.md](CHANGELOG.md) — история версий
- [CONTRIBUTING.md](CONTRIBUTING.md) — правила разработки
- [SECURITY.md](SECURITY.md) — сообщение об уязвимостях
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — уведомления о сторонних компонентах

Сообщения об ошибках и предложения следует отправлять через раздел Issues репозитория GitHub
после его публикации. Об уязвимостях нельзя сообщать в публичных issues; порядок описан в
[SECURITY.md](SECURITY.md).
