# Camera Recorder

Camera Recorder — приложение для Linux для предпросмотра веб-камеры, записи MP4-видео
(H.264/HEVC) со звуком AAC и управления фокусом через V4L2. Интерфейс построен на GTK4,
обработка медиа — на GStreamer, реализация — Python 3 с PyGObject.

Основная проверенная платформа — **ALT Linux 11, GNOME 48, Wayland, x86_64**. Другие
дистрибутивы Linux, рабочие столы, сеансы X11 и модели камер не проверялись.

Текущая версия исходников: **0.2.4**. См. [CHANGELOG.md](CHANGELOG.md) и
[README.md](README.md) (английская версия).

## Возможности

- обнаружение V4L2-камер через sysfs и GStreamer; устойчивые ID по VID/PID/serial, если они
  доступны, без жёсткой привязки к `/dev/videoN`;
- переключение камер и перечисление поддерживаемых видеорежимов, профили качества, запись
  H.264/HEVC в MP4;
- необязательная запись звука (AAC) с выбранного микрофона, усиление 0–200 % и индикатор
  уровня;
- предпросмотр через `gtk4paintablesink` с резервным путём `appsink`;
- автофокус и ручной фокус V4L2 через фоновый поток с проверкой поколений и тайм-аутами;
- минималистичный режим (F11, выход по Esc), адаптивные элементы управления и размер окна
  для 16:9, 4:3 и других поддерживаемых соотношений сторон;
- необязательное размытие фона с включённой моделью MediaPipe Selfie Segmentation ONNX через
  OpenCV DNN или ONNX Runtime;
- сохранение настроек по камере в `$XDG_CONFIG_HOME/camera-recorder/config.json`;
- диагностика: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`,
  `--gui-selftest`.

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
- GTK 4.20 (GTK4), GStreamer 1.26
- V4L2 ioctl через Python `ctypes`/`fcntl`
- источники звука PulseAudio/PipeWire, кодирование AAC и `mp4mux` в GStreamer
- необязательный стек размытия: NumPy, OpenCV (DNN) и/или ONNX Runtime
- включённая модель: MediaPipe Selfie Segmentation ONNX, Apache-2.0

## Системные требования

- Основная проверенная система: **ALT Linux 11, GNOME 48, Wayland, x86_64**
- Python 3.10+ с PyGObject и GObject Introspection
- GTK 4 (проверено с 4.20.3)
- GStreamer 1.20+ (проверено с 1.26.10) с плагинами base, good, bad и libav, а также
  `gst-plugin-gtk4` для `gtk4paintablesink`
- кодировщики H.264/HEVC, доступные в GStreamer (программные и/или VA-API)
- доступ к `/dev/video*` через V4L2; пользователь обычно должен входить в группу `video`
- необязательно: NumPy и OpenCV (или ONNX Runtime) для размытия фона

## Установка в ALT Linux

Удалённого репозитория пакетов и опубликованного релиза пока нет. Установите системные
зависимости средствами ALT:

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir gstreamer1.0 gst-plugins-base1.0 gst-plugins-good1.0 \
  gst-plugins-bad1.0 gst-libav gst-plugin-gtk4
```

Для размытия фона дополнительно установите `python3-module-numpy` и `python3-module-opencv`.
После локальной сборки пакета установите RPM штатным пакетным менеджером ALT (`epm` или
`apt-get`) либо установите Flatpak-пакет командой `flatpak install --user <bundle>`. RPM и
DEB, собранные при подготовке, распаковывались и проверялись, но не устанавливались в
систему.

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

- `camera-recorder-0.2.4-alt1.x86_64.rpm`
- `camera-recorder_0.2.4_amd64.deb`
- `camera-recorder-0.2.4-x86_64.AppImage`

DEB и AppImage включают необязательный каталог vendor, если существует `python/.blur-deps`.

Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

Скрипту нужны `flatpak` и runtime `org.gnome.Platform//48`. Результат —
`dist/camera-recorder-0.2.4.flatpak`.

## Тестирование

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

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

- Версия 0.2.4 не объявлена окончательным релизом. Визуальная проверка размытия фона с
  человеком в кадре не выполнялась.
- Фактическое перетаскивание минималистичного окна мышью в GNOME Wayland не автоматизировано;
  модульные тесты проверяют предикат и вызов `Gdk.Toplevel.begin_move`.
- 4:3 и смена соотношения сторон реальных камер проверены только модульными тестами. Доступные
  потоки камер в проверенном профиле — 16:9.
- Ручное изменение размера окна во всех адаптивных диапазонах и состояние `tiny` не проверены
  мышью. Внешние углы окна зависят от композитора; X11/XWayland и прозрачность не проверялись.
- Автоскрытие панели и режим «Заполнить» не реализованы.
- RPM рассчитывает на системные NumPy/OpenCV для размытия; в окружении подготовки эти
  пакеты не были установлены в систему.
- Требуют проверки на целевом оборудовании: общая совместимость камер, длительные записи,
  переподключение USB и синхронизация A/V.
- Полный ручной GUI-регресс 0.2.3 не повторялся; для 0.2.4 выполнялись автоматические тесты,
  GUI self-test и проверки Flatpak runtime.

## Лицензия

Собственный исходный код Camera Recorder распространяется под **GNU GPL v3.0 only**
(SPDX: `GPL-3.0-only`). Полный официальный текст лицензии — в [LICENSE](LICENSE).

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
