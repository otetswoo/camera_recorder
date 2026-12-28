<p align="center">
  <img src="https://raw.githubusercontent.com/otetswoo/camera_recorder/main/python/data/icons/hicolor/scalable/apps/io.github.otetswoo.camerarecorder.svg" width="128" height="128" alt="Camera Recorder">
</p>

<h1 align="center">Camera Recorder</h1>

<p align="center">
  <b>Камера перед глазами. Запись — в файл.</b><br>
  Предпросмотр веб-камеры и запись видео со звуком в Linux, на GTK4 и GStreamer.
</p>

<p align="center"><a href="README.md">English</a> · <b>Русский</b></p>

<p align="center">
  <a href="https://github.com/otetswoo/camera_recorder/releases/latest"><img src="https://img.shields.io/github/v/release/otetswoo/camera_recorder?style=flat-square&label=release" alt="Последний релиз"></a>
  <a href="https://github.com/otetswoo/camera_recorder/releases"><img src="https://img.shields.io/github/downloads/otetswoo/camera_recorder/total?style=flat-square&label=downloads" alt="Скачивания"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-blue?style=flat-square" alt="Лицензия: GPL-3.0-only"></a>
  <a href="https://github.com/otetswoo/camera_recorder/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/otetswoo/camera_recorder/ci.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux">
  <a href="docs/ru/install.md"><img src="https://img.shields.io/badge/RPM-555?style=flat-square" alt="Пакет RPM"></a>
  <a href="docs/ru/install.md"><img src="https://img.shields.io/badge/DEB-555?style=flat-square&logo=debian&logoColor=white" alt="Пакет DEB"></a>
  <a href="docs/ru/install.md"><img src="https://img.shields.io/badge/Flatpak-555?style=flat-square&logo=flatpak&logoColor=white" alt="Пакет Flatpak"></a>
  <a href="docs/ru/install.md"><img src="https://img.shields.io/badge/AppImage-555?style=flat-square" alt="AppImage"></a>
  <a href="docs/ru/building.md"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
</p>

## Скачать

<p align="center">
  <a href="https://github.com/otetswoo/camera_recorder/releases/latest"><img src="https://img.shields.io/badge/%D0%A1%D0%BA%D0%B0%D1%87%D0%B0%D1%82%D1%8C%20%D0%B4%D0%BB%D1%8F%20Linux-ff9a3c?style=for-the-badge&logo=linux&logoColor=white" alt="Скачать для Linux"></a>
</p>

Последний релиз — [v0.6.0](https://github.com/otetswoo/camera_recorder/releases/tag/v0.6.0). Пакеты в нём собраны для `x86_64`:

- [RPM для ALT Linux](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0-alt1.x86_64.rpm)
- [DEB для Debian/Ubuntu](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder_0.6.0_amd64.deb)
- [Flatpak-пакет](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0-x86_64.AppImage)
- [SHA256SUMS](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/SHA256SUMS)

В ALT Linux одна строка скачивает RPM из последнего релиза, проверяет его и устанавливает через `apt-get`. Для установки нужны права администратора (`sudo` или сеанс root):

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Повторный запуск той же строки обновляет установленную версию. `--check` проверяет систему и доступность подходящего RPM, `--version` показывает последнюю доступную версию, `--help` — остальные режимы. Подробнее — в [docs/ru/install.md](docs/ru/install.md).

После установки откройте **Camera Recorder** в меню приложений или запустите `camera-recorder`. Выберите камеру и микрофон, в настройках задайте профиль и параметры вывода и нажмите запись. Подробнее — в [docs/ru/usage.md](docs/ru/usage.md).

AppImage не полностью автономен: он использует системный стек Python, GTK4 и GStreamer. Системные зависимости для всех форматов пакетов — в [docs/ru/building.md](docs/ru/building.md).

## Что умеет

**🪟 Интерфейс**
- Современный дизайн: предпросмотр — главный элемент, тёмная плавающая капсула управления, аккуратная типографика и адаптивная компоновка.
- Настройки разбиты на 8 категорий и открываются по одной; раздел **«Интерфейс»** содержит выбор языка и темы оформления (Автоматически / Светлый / Тёмный), изменения применяются сразу.
- Единая современная шапка окна у главного окна, настроек и диалогов; тёмная и светлая темы без перезапуска.
- Таймер длительности записи в капсуле и минималистичной панели; после остановки записи появляется всплывающее уведомление **«Файл сохранен {путь}»**.
- Переключатель режимов в шапке: **«Одна камера»**, **«Две камеры»**, **«Скринкаст»** и **минимальный режим**; меню системного трея содержит «Показать окно», «Начать/Остановить запись» и «Выход», а иконки трея сделаны для светлой и тёмной темы.

**🎥 Камера**
- Находит V4L2-камеры через sysfs и GStreamer, а устойчивые ID устройств берёт из VID/PID/serial, когда они доступны; жёсткой привязки к `/dev/videoN` нет.
- Показывает реальные режимы камеры: разрешение, частоту кадров и формат входного потока (YUYV, MJPG и другие). Ручной ввод ширины и высоты проверяется по тому же списку.
- Переключает камеры и режимы; во время записи выбор заблокирован.
- Режим **«Две камеры»** с основной и фронтальной камерами, кнопкой смены камер и рамкой-маской фронтальной камеры: прямоугольник, скруглённый прямоугольник или круг, шесть положений и размер 10–60 %.
- **Трансляция экрана** как источник: захват через PipeWire-портал в Wayland (GNOME, KDE Plasma и другие порталы) или в X11, а также необязательная веб-камера в углу, которую можно отключить или настроить отдельно.

**⚙️ Запись**
- Три профиля — **Минимальный**, **Стандарт**, **Высокое качество** — или ручные настройки разрешения, частоты кадров, входного формата, видеокодека, битрейта, контейнера, аудиокодека, кодировщика, микрофона и папки сохранения.
- MP4 (H.264 / H.265 + AAC), MKV (H.264 / H.265 / VP9 / AV1 + AAC или Opus) и WebM (VP9 / AV1 + Opus); точный набор зависит от установленных плагинов GStreamer. Несовместимые сочетания отклоняются или заменяются совместимым вариантом с предупреждением.
- Незавершённые файлы остаются с расширением `.part` и не выдаются за готовые MP4.
- Качество записи (профиль и битрейт) хранится отдельно для режимов **«Одна камера»**, **«Две камеры»** и **«Скринкаст»**; для экранного потока действует нижний порог битрейта по разрешению и FPS, чтобы не было артефактов при быстром движении на экране.
- В режиме **«Скринкаст»** также доступны разрешение и FPS видео, обратный отсчёт 0–10 секунд перед записью и экспорт GIF с частотой 5–30 кадров/с после остановки.

**🎙️ Звук**
- Необязательная запись с выбранного микрофона, усиление 0–200 % и отображение уровня.
- PulseAudio, PipeWire через слой совместимости Pulse и ALSA — всё через GStreamer. В старом PulseAudio (например, на XFCE4) используется резервный разбор текстового вывода `pactl list sources`, поэтому поиск микрофона и индикатор уровня продолжают работать.

**🖥️ Предпросмотр**
- Предпросмотр выводится через `gtk4paintablesink`; если этот приёмник GStreamer недоступен, используется резервный `appsink`.
- Встроенный блок информации о потоке в правом верхнем углу предпросмотра, включается в настройках.
- Минималистичный режим окна (`F11` — включение, `Esc` — выход) с размером окна от 5 до 100 % разрешения экрана: элементы интерфейса уменьшаются пропорционально, а предпросмотр заполняет окно без чёрных полей.
- Свободное изменение размеров окна без привязки к разрешению камеры.
- Запуск и остановка записи клавишей `Пробел`.

**🎯 Фокус и размытие**
- Автофокус и ручной абсолютный фокус V4L2 на камерах, которые предоставляют эти элементы управления; недоступные элементы управления отключаются, а причина показывается пользователю.
- Необязательное размытие фона: встроенная модель MediaPipe Selfie Segmentation (ONNX) работает через OpenCV DNN или ONNX Runtime. Сохранённая настройка не сбрасывается, пока компоненты недоступны.
- Фокус и размытие фона сохраняются отдельно для каждой камеры; одна и та же камера может использовать разные эффекты в разных режимах съёмки.

**🩺 Диагностика без GUI**
- `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest` и `--reset-config` работают из терминала и сообщают о недостающих компонентах с подсказками по пакетам.

**📁 Настройки по камерам**
- Хранятся в `$XDG_CONFIG_HOME/camera-recorder/config.json` (обычно `~/.config/camera-recorder/config.json`), схема версии 2, атомарная запись, привязка к устойчивому ID камеры.

## Скриншоты

<p align="center">
  <img src="docs/images/camera-recorder-main.png" width="440" alt="Главное окно Camera Recorder">
  <img src="docs/images/camera-recorder-settings.png" width="300" alt="Окно настроек Camera Recorder">
</p>

## Документация

- [Установка, обновление, удаление](docs/ru/install.md): RPM, DEB, Flatpak, AppImage, установщик одной строкой
- [Использование Camera Recorder](docs/ru/usage.md): запуск, профили, кодеки, звук, фокус, размытие, проверки из командной строки, настройки
- [Требования, сборка, упаковка](docs/ru/building.md): поддерживаемые платформы, сборка из исходников, тесты, CI
- [Известные ограничения и устранение проблем](docs/ru/troubleshooting.md)
- [CHANGELOG.md](CHANGELOG.md) — история изменений
- [English version](README.md) · Docs in English: [install](docs/install.md) · [usage](docs/usage.md) · [building](docs/building.md) · [troubleshooting](docs/troubleshooting.md)

## Участие и благодарности

Ошибки и идеи: [issues](https://github.com/otetswoo/camera_recorder/issues). Правила, стиль и тестирование: [CONTRIBUTING.md](CONTRIBUTING.md). Об уязвимостях сообщайте через [SECURITY.md](SECURITY.md) — приватно, не в публичных issues.

Camera Recorder опирается на GTK4, GStreamer и PyGObject. Встроенная модель сегментации — MediaPipe Selfie Segmentation (Apache-2.0). Уведомления о сторонних компонентах: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Автор: Vladimir Kalyuzhin.

## Лицензия

[GPL-3.0-only](LICENSE). Встроенная модель MediaPipe Selfie Segmentation распространяется под [Apache-2.0](LICENSES/Apache-2.0.txt).
