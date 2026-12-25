[README.ru.md](../../README.ru.md) · [English](../building.md) · [Установка](install.md) · [Использование](usage.md) · [Сборка](building.md) · [Устранение проблем](troubleshooting.md)

---

# Сборка из исходников

## Требования и поддерживаемые платформы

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

### Требования к окружению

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
- В опубликованных релизах пакеты собраны только для архитектуры `x86_64`. Установщик `install.sh` поддерживает архитектуры `x86_64` и `aarch64` при условии, что в релизе действительно опубликован соответствующий RPM; подробности установки — в разделе [Установка](install.md).

В ALT Linux системные зависимости можно установить с правами администратора. Используйте `sudo`, если он настроен, или выполните ту же команду пакетного менеджера от root (например, после `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

Для размытия фона дополнительно установите `python3-module-numpy` и `python3-module-opencv`.

## Сборка пакетов

### RPM, DEB и AppImage

Для сборки RPM, DEB и AppImage:

```sh
./python/scripts/build-all.sh
```

Скрипту нужны `rpmbuild`, `dpkg-deb`, Python 3 и исполняемый `appimagetool` (путь по умолчанию — `build/appimage-tools/appimagetool-x86_64.AppImage`; можно задать `APPIMAGETOOL`). Скрипт не устанавливает пакеты в систему. Артефакты создаются в `dist/` с именами на основе `<version>`, например `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` и `camera-recorder-<version>-x86_64.AppImage`.

DEB и AppImage включают необязательный каталог vendor только при наличии `python/.blur-deps`. AppImage использует системный стек Python/GTK/GStreamer и требует соответствующих зависимостей на целевой системе, как описано в разделе [Установка](install.md).

### Flatpak

Для сборки Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

Скрипту нужны `flatpak` и runtime `org.gnome.Platform//48`; результат — `dist/camera-recorder-0.5.0.flatpak`. Sandbox Flatpak использует Wayland с резервным X11, сокет PulseAudio для микрофона, `--device=all` для V4L2 `/dev/video*` (отдельного V4L2-разрешения Flatpak нет) и `--filesystem=xdg-videos`. Camera Portal не используется GStreamer `v4l2src`; без `--device=all` или рабочего портала камера недоступна, и приложение сообщает об ошибке, а не завершается аварийно.

## Проверка исходников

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

## Документация для разработчиков

- [python/README.md](../../python/README.md) — заметки разработчика
- [python/docs/architecture-python.md](../../python/docs/architecture-python.md) — архитектура
- [python/docs/report-0.2.4.md](../../python/docs/report-0.2.4.md) — отчёт о проверке 0.2.4
- [python/docs/report-0.2.3.md](../../python/docs/report-0.2.3.md) — отчёт 0.2.3
- [python/docs/research-blur-segmentation.md](../../python/docs/research-blur-segmentation.md) — исследование размытия фона
- [python/packaging/flatpak/README.md](../../python/packaging/flatpak/README.md) — сборка и ограничения Flatpak

---

[Назад к README](../../README.ru.md)
