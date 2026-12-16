# Уведомления о сторонних компонентах / Third-Party Notices

[Русский](#русский) / [English](#english)

## Русский

Собственный исходный код Camera Recorder лицензирован под GNU GPL v3.0 only (`GPL-3.0-only`); см.
[LICENSE](LICENSE). Этот файл перечисляет сторонние компоненты, используемые проектом, их лицензии,
источники и сведения о том, распространяются ли они. Сторонние компоненты остаются под своими
лицензиями и не перелицензируются Camera Recorder.

Сведения ниже собраны из локальных метаданных пакетов, включённых файлов и метаданных upstream,
доступных на 2026-12-15. Это фактическая инвентаризация, а не юридическая консультация. Метаданные
лицензий из RPM-пакетов ALT Linux и метаданных Python-пакетов не заменялись отдельной юридической
проверкой каждого текста лицензии upstream.

### 1. Включено в исходный репозиторий

| Компонент | Версия | Лицензия | Источник | Распространение |
|---|---|---|---|---|
| MediaPipe Selfie Segmentation ONNX model (`python/models/mediapipe-selfie-segmentation.onnx`) | fp32, 462,352 bytes; SHA-256 `3241ac4ad8aa35bdaf33946776db29f7c283a413aa0b0dacb9483594b4531aad` | Apache-2.0 | Модель преобразована проектом `onnx-community`: <https://huggingface.co/onnx-community/mediapipe_selfie_segmentation> (`onnx/model.onnx`); upstream Google MediaPipe: <https://github.com/google-ai-edge/mediapipe> | Включена в исходный репозиторий и в сборки RPM, DEB, AppImage и Flatpak |
| Camera Recorder icon and CSS | 0.3.0 | GPL-3.0-only | Ресурс проекта `python/data/icons/hicolor/scalable/apps/io.github.otetswoo.camerarecorder.svg`; CSS виджетов — исходный код в `python/camera_recorder/ui/widgets.py` | Включено; сторонние шрифты и иконочные шрифты не используются |

Лицензия модели проверена по метаданным модели Hugging Face (`license: apache-2.0`)
и лицензии upstream-репозитория MediaPipe (Apache License 2.0). Полный текст Apache-2.0
приведён в [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt).

Дополнительные исследовательские модели в `python/research/blur/models/` являются локальными
исследовательскими входными данными и не распространяются в публичном репозитории. Их исходные URL
и зафиксированные лицензии хранятся в `python/research/blur/models/manifest.json`; они не входят
в пакет приложения.

### 2. Системные зависимости времени выполнения (не включены в исходный репозиторий и RPM)

Эти компоненты устанавливаются операционной системой или предоставляются runtime Flatpak;
они не поставляются в исходном репозитории и в пакете RPM.

| Компонент | Проверенная версия | Лицензия | Источник / установка | Распространение |
|---|---|---|---|---|
| Python | 3.12.13 | PSF-2.0 (`Python` в метаданных ALT RPM) | ALT `python3` | Системная зависимость |
| PyGObject | 3.50.0 | LGPL-2.1-or-later | ALT `python3-module-pygobject3` / `python3-module-pygobject3-nox`; <https://gitlab.gnome.org/GNOME/pygobject> | Системная зависимость |
| GTK 4 | 4.20.3 | LGPL-2.0-or-later (по метаданным ALT RPM) | ALT `libgtk4`, `libgtk4-gir`; <https://www.gtk.org/> | Системная зависимость |
| GStreamer core and plugins base/good/bad | 1.26.10 | LGPL-2.0-or-later (метаданные ALT `LGPLv2+`) | ALT `gstreamer1.0`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `libgstreamer1.0-gir`; <https://gstreamer.freedesktop.org/> | Системная зависимость |
| GStreamer libav plugin | 1.26.10 | LGPL-2.1 (метаданные ALT RPM) | ALT `gst-libav` | Системная зависимость |
| `gst-plugin-gtk4` (`gtk4paintablesink`) | 0.13.7 | MPL-2.0 | ALT `gst-plugin-gtk4`; <https://gitlab.freedesktop.org/gstreamer/gst-plugins-rs> | Системная зависимость |
| NumPy | 1.26.5 (системная проверка); 2.5.5 в локальном vendor | BSD-3-Clause (системные метаданные; vendor wheel включает компоненты BSD-3-Clause, 0BSD, MIT, Zlib и CC0-1.0) | ALT `python3-module-numpy` или PyPI `numpy` (<https://pypi.org/project/numpy/>) | Необязательно; системный пакет или включение в DEB/AppImage/Flatpak при наличии vendor |
| OpenCV Python bindings | 5.1.0.95 в локальном vendor | Обёртка MIT; OpenCV Apache-2.0; включённые сторонние лицензии в `cv2/LICENSE-3RD-PARTY.txt` | PyPI `opencv-python-headless` (<https://pypi.org/project/opencv-python-headless/>); для RPM рекомендован ALT `python3-module-opencv` | Необязательно; системный пакет или включение в DEB/AppImage/Flatpak при наличии vendor |
| ONNX Runtime | 1.32.0 в локальном vendor | MIT; уведомления сторонних компонентов в `onnxruntime/ThirdPartyNotices.txt` | PyPI `onnxruntime` (<https://pypi.org/project/onnxruntime/>); <https://onnxruntime.ai/> | Необязательно; включение в DEB/AppImage/Flatpak при наличии vendor |

Плагины-кодировщики GStreamer обнаруживаются динамически. Программные кодировщики, такие как `x264enc` или
`x265enc`, могут поставляться отдельными системными пакетами плагинов GStreamer с GPL-совместимыми лицензиями
(например, libx264/libx265 распространяются под GPL-2.0-or-later); они не включены в исходный
репозиторий или RPM. Приложение не включает в себя библиотеки кодеков.

### 3. Необязательные Python-пакеты в локальных каталогах vendor

`python/.blur-deps/` и `python/.test-deps/` исключены из Git. Скрипты сборки копируют
выбранные каталоги из `.blur-deps` в пакеты DEB, AppImage и Flatpak при их наличии.

| Компонент | Версия | Лицензия (метаданные пакета) | Источник | Распространение / примечания |
|---|---|---|---|---|
| NumPy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | PyPI `numpy==2.5.5` | Копируется в vendor при наличии; лицензия копируется в `vendor/numpy/LICENSE.txt` |
| OpenBLAS (bundled with NumPy) | `libscipy_openblas64` в NumPy 2.5.5 | BSD-3-Clause (OpenBLAS) | Включённая общая библиотека `numpy.libs/libscipy_openblas64*.so` | Копируется вместе с `numpy.libs`; покрывается файлом лицензии/уведомлениями NumPy |
| opencv-python-headless | 5.1.0.95 | Обёртка MIT; OpenCV Apache-2.0; включённые FFmpeg, libvpx, libaom, dav1d, libavif, libpng, OpenBLAS и другие компоненты, перечисленные в `cv2/LICENSE-3RD-PARTY.txt` | PyPI `opencv-python-headless==5.1.0.95` | `cv2` и `opencv_python_headless.libs` копируются при наличии; файлы лицензий остаются вместе с `cv2` |
| ONNX Runtime | 1.32.0 | MIT и `onnxruntime/ThirdPartyNotices.txt` (MPL-2.0, Apache-2.0, MIT, BSD и другие компоненты) | PyPI `onnxruntime==1.32.0` | `onnxruntime` копируется при наличии; файлы лицензий остаются в пакете |
| flatbuffers | 26.12.11 | Apache-2.0 | PyPI `flatbuffers==26.12.11` | Присутствует в локальном `.blur-deps`; не копируется текущими скриптами сборки vendor |
| protobuf | 7.37.0 | BSD-3-Clause | PyPI `protobuf==7.37.0` | Присутствует в локальном `.blur-deps`; не копируется текущими скриптами сборки vendor |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | PyPI `packaging==26.4` | Присутствует в `.blur-deps` и `.test-deps`; не копируется в vendor приложения |

Wheel OpenCV включает сборку FFmpeg с пометкой `LGPL 2.1` (проверка строк не показывает конфигурацию
`--enable-gpl`); `libx264`/`libx265` не обнаружены в `cv2.abi3.so`.
Каталог `opencv_python_headless.libs` содержит дополнительные включённые библиотеки, в том числе
libaom, libavcodec, libavformat, libavif, libavutil, libdav1d, libgfortran, libopenblas,
libpng, libquadmath, libswresample, libswscale и libvpx; см.
`python/.blur-deps/opencv_python_headless-5.1.0.95.dist-info/LICENSE-3RD-PARTY.txt` локально.

### 4. Зависимости для разработки и тестирования

Они используются только для запуска тестов или подготовки сборок и не распространяются в пакетах
приложения.

| Компонент | Проверенная версия | Лицензия | Источник |
|---|---|---|---|
| pytest | 9.2.0 (локальный `.test-deps`); 8.3.5 (метаданные системного пакета ALT) | MIT | PyPI / ALT `python3-module-pytest` |
| iniconfig | 2.3.1 | MIT | PyPI |
| pluggy | 1.7.0 | MIT | PyPI |
| Pygments | 2.21.0 | BSD-2-Clause | PyPI |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | PyPI |
| rpmbuild / rpm | system | GPL / LGPL (системные пакеты) | ALT Linux build tools |
| dpkg-deb / fakeroot | system | GPL-2.0-or-later (по upstream-инструментам упаковки Debian) | ALT Linux build tools |
| appimagetool | system/local tool | MIT (AppImageKit/appimagetool) | Не включён в репозиторий |
| flatpak | system | LGPL-2.1-or-later (по upstream Flatpak) | Пакет ALT Linux |
| GNOME Platform runtime 48 | 48 | Набор upstream-компонентов runtime; не включён в этот репозиторий | Flatpak runtime, используемый `build-flatpak.sh` |

### 5. Оценка совместимости с GPL-3.0-only

- В собственном коде проекта нет известных скопированных сторонних фрагментов, включённых шрифтов/иконочных
  шрифтов или несовместимых ресурсов. Решение владельца — лицензировать его под `GPL-3.0-only`.
- Компоненты Apache-2.0 (включая включённую модель), MIT, BSD-3-Clause, BSD-2-Clause, MPL-2.0, LGPL-2.x
  и PSF-2.0 совместимы с распространением объединённого приложения под
  GPL-3.0-only при условии сохранения уведомлений и текстов лицензий. Динамические системные библиотеки
  остаются отдельными произведениями, устанавливаемыми дистрибутивом/runtime.
- Блокирующей несовместимости лицензий среди проверенных компонентов не обнаружено. Локальный wheel OpenCV
  использует сборку FFmpeg с лицензией LGPL без обнаруженных `libx264`/`libx265`; GPL-плагины кодеков, если
  они присутствуют, являются отдельными системными пакетами, устанавливаемыми пользователем или дистрибутивом.
- Тексты лицензий для необязательных vendor-wheel сохраняются внутри пакетов DEB/AppImage/Flatpak, а
  NumPy LICENSE.txt копируется в `vendor/numpy/LICENSE.txt` скриптами сборки. Для
  RPM зависимости поставляются из системных пакетов ALT, и применяются их собственные метаданные лицензий/уведомления.
- Исходные URL и метаданные лицензий для моделей, wheel и системных пакетов следует перепроверять
  при каждом обновлении зависимости или версии модели. Настоящая инвентаризация не заменяет полные
  тексты лицензий upstream.

## English

Camera Recorder's own source code is licensed under GNU GPL v3.0 only (`GPL-3.0-only`); see
[LICENSE](LICENSE). This file lists third-party components used by the project, their licenses,
sources and whether they are distributed. Third-party components remain under their own
licenses and are not relicensed by Camera Recorder.

Information below was collected from local package metadata, the bundled files and upstream
metadata available on 2026-12-15. It is a factual inventory, not legal advice. License metadata
from ALT Linux RPM packages and Python package metadata was not replaced by a separate legal
review of every upstream license text.

### 1. Bundled in the source repository

| Component | Version | License | Source | Distribution |
|---|---|---|---|---|
| MediaPipe Selfie Segmentation ONNX model (`python/models/mediapipe-selfie-segmentation.onnx`) | fp32, 462,352 bytes; SHA-256 `3241ac4ad8aa35bdaf33946776db29f7c283a413aa0b0dacb9483594b4531aad` | Apache-2.0 | Model converted by `onnx-community`: <https://huggingface.co/onnx-community/mediapipe_selfie_segmentation> (`onnx/model.onnx`); upstream Google MediaPipe: <https://github.com/google-ai-edge/mediapipe> | Included in the source repository and in RPM, DEB, AppImage and Flatpak builds |
| Camera Recorder icon and CSS | 0.3.0 | GPL-3.0-only | Project asset `python/data/icons/hicolor/scalable/apps/io.github.otetswoo.camerarecorder.svg`; widget CSS is source code in `python/camera_recorder/ui/widgets.py` | Included; no third-party fonts or icon fonts are used |

The model license was checked against the Hugging Face model metadata (`license: apache-2.0`)
and the upstream MediaPipe repository license (Apache License 2.0). The full Apache-2.0 text
is provided in [LICENSES/Apache-2.0.txt](LICENSES/Apache-2.0.txt).

The extra research models in `python/research/blur/models/` are local research inputs and are
not distributed in the public repository. Their source URLs and recorded licenses are kept in
`python/research/blur/models/manifest.json`; they are not part of the application package.

### 2. System runtime dependencies (not bundled in source or RPM)

These components are installed by the operating system or provided by the Flatpak runtime;
they are not shipped in the source repository or in the RPM package.

| Component | Version checked | License | Source / installation | Distribution |
|---|---|---|---|---|
| Python | 3.12.13 | PSF-2.0 (`Python` in ALT RPM metadata) | ALT `python3` | System dependency |
| PyGObject | 3.50.0 | LGPL-2.1-or-later | ALT `python3-module-pygobject3` / `python3-module-pygobject3-nox`; <https://gitlab.gnome.org/GNOME/pygobject> | System dependency |
| GTK 4 | 4.20.3 | LGPL-2.0-or-later (per ALT RPM metadata) | ALT `libgtk4`, `libgtk4-gir`; <https://www.gtk.org/> | System dependency |
| GStreamer core and plugins base/good/bad | 1.26.10 | LGPL-2.0-or-later (ALT `LGPLv2+` metadata) | ALT `gstreamer1.0`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `libgstreamer1.0-gir`; <https://gstreamer.freedesktop.org/> | System dependency |
| GStreamer libav plugin | 1.26.10 | LGPL-2.1 (ALT RPM metadata) | ALT `gst-libav` | System dependency |
| `gst-plugin-gtk4` (`gtk4paintablesink`) | 0.13.7 | MPL-2.0 | ALT `gst-plugin-gtk4`; <https://gitlab.freedesktop.org/gstreamer/gst-plugins-rs> | System dependency |
| NumPy | 1.26.5 (system check); 2.5.5 in local vendor | BSD-3-Clause (system metadata; vendor wheel includes BSD-3-Clause, 0BSD, MIT, Zlib and CC0-1.0 components) | ALT `python3-module-numpy` or PyPI `numpy` (<https://pypi.org/project/numpy/>) | Optional; system package or bundled in DEB/AppImage/Flatpak when vendor exists |
| OpenCV Python bindings | 5.1.0.95 in local vendor | Wrapper MIT; OpenCV Apache-2.0; bundled third-party licenses in `cv2/LICENSE-3RD-PARTY.txt` | PyPI `opencv-python-headless` (<https://pypi.org/project/opencv-python-headless/>); ALT `python3-module-opencv` is recommended for RPM | Optional; system package or bundled in DEB/AppImage/Flatpak when vendor exists |
| ONNX Runtime | 1.32.0 in local vendor | MIT; third-party notices in `onnxruntime/ThirdPartyNotices.txt` | PyPI `onnxruntime` (<https://pypi.org/project/onnxruntime/>); <https://onnxruntime.ai/> | Optional; bundled in DEB/AppImage/Flatpak when vendor exists |

GStreamer encoder plugins are discovered dynamically. Software encoders such as `x264enc` or
`x265enc` may come from separate system GStreamer plugin packages with GPL-compatible licenses
(for example libx264/libx265 are GPL-2.0-or-later); they are not included in the source
repository or RPM. The application does not bundle codec libraries.

### 3. Optional Python packages present in local vendor directories

`python/.blur-deps/` and `python/.test-deps/` are excluded from Git. The build scripts copy
selected directories from `.blur-deps` into DEB, AppImage and Flatpak packages when present.

| Component | Version | License (package metadata) | Source | Distribution / notes |
|---|---|---|---|---|
| NumPy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | PyPI `numpy==2.5.5` | Copied to vendor when present; license copied to `vendor/numpy/LICENSE.txt` |
| OpenBLAS (bundled with NumPy) | `libscipy_openblas64` in NumPy 2.5.5 | BSD-3-Clause (OpenBLAS) | Bundled shared library `numpy.libs/libscipy_openblas64*.so` | Copied with `numpy.libs`; covered by NumPy license file/notices |
| opencv-python-headless | 5.1.0.95 | MIT wrapper; OpenCV Apache-2.0; bundled FFmpeg, libvpx, libaom, dav1d, libavif, libpng, OpenBLAS and other components listed in `cv2/LICENSE-3RD-PARTY.txt` | PyPI `opencv-python-headless==5.1.0.95` | `cv2` and `opencv_python_headless.libs` copied when present; its license files remain with `cv2` |
| ONNX Runtime | 1.32.0 | MIT plus `onnxruntime/ThirdPartyNotices.txt` (MPL-2.0, Apache-2.0, MIT, BSD and other components) | PyPI `onnxruntime==1.32.0` | `onnxruntime` copied when present; its license files remain in the package |
| flatbuffers | 26.12.11 | Apache-2.0 | PyPI `flatbuffers==26.12.11` | Present in local `.blur-deps`; not copied by current vendor build scripts |
| protobuf | 7.37.0 | BSD-3-Clause | PyPI `protobuf==7.37.0` | Present in local `.blur-deps`; not copied by current vendor build scripts |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | PyPI `packaging==26.4` | Present in `.blur-deps` and `.test-deps`; not copied into application vendor |

The OpenCV wheel includes an FFmpeg build marked `LGPL 2.1` (checked strings show no
`--enable-gpl` configuration); `libx264`/`libx265` were not found in `cv2.abi3.so`. The
`opencv_python_headless.libs` directory contains additional bundled libraries including
libaom, libavcodec, libavformat, libavif, libavutil, libdav1d, libgfortran, libopenblas,
libpng, libquadmath, libswresample, libswscale and libvpx; see
`python/.blur-deps/opencv_python_headless-5.1.0.95.dist-info/LICENSE-3RD-PARTY.txt` locally.

### 4. Development and test dependencies

These are used only to run tests or prepare builds and are not distributed in application
packages.

| Component | Version checked | License | Source |
|---|---|---|---|
| pytest | 9.2.0 (local `.test-deps`); 8.3.5 (system ALT package metadata) | MIT | PyPI / ALT `python3-module-pytest` |
| iniconfig | 2.3.1 | MIT | PyPI |
| pluggy | 1.7.0 | MIT | PyPI |
| Pygments | 2.21.0 | BSD-2-Clause | PyPI |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | PyPI |
| rpmbuild / rpm | system | GPL / LGPL (system packages) | ALT Linux build tools |
| dpkg-deb / fakeroot | system | GPL-2.0-or-later (per upstream Debian packaging tools) | ALT Linux build tools |
| appimagetool | system/local tool | MIT (AppImageKit/appimagetool) | Not bundled in the repository |
| flatpak | system | LGPL-2.1-or-later (per upstream Flatpak) | ALT Linux packaged tool |
| GNOME Platform runtime 48 | 48 | Collection of upstream runtime components; not bundled in this repository | Flatpak runtime used by `build-flatpak.sh` |

### 5. GPL-3.0-only compatibility assessment

- The project's own code has no known copied third-party fragments, bundled fonts/icon fonts
  or incompatible assets. The owner's decision is to license it under `GPL-3.0-only`.
- Apache-2.0 (including the bundled model), MIT, BSD-3-Clause, BSD-2-Clause, MPL-2.0, LGPL-2.x
  and PSF-2.0 components are compatible with distribution of the combined application under
  GPL-3.0-only, subject to preserving notices and license texts. Dynamic system libraries
  remain separate works installed by the distribution/runtime.
- No blocking license incompatibility was found in the checked components. The local OpenCV
  wheel uses an LGPL FFmpeg build without detected `libx264`/`libx265`; GPL codec plugins, if
  present, are separate system packages installed by the user or distribution.
- License texts for optional vendor wheels are kept inside DEB/AppImage/Flatpak packages, and
  NumPy's LICENSE.txt is copied into `vendor/numpy/LICENSE.txt` by the build scripts. For the
  RPM, dependencies come from ALT system packages and their own license metadata/notices apply.
- Source URLs and license metadata for models, wheels and system packages should be rechecked
  whenever a dependency or model version is updated. This inventory does not replace the
  complete upstream license texts.
