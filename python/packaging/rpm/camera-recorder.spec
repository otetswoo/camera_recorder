Name:           camera-recorder
Version:        0.2.5
Release:        alt1
Summary:        Запись видео с веб-камеры
License:        GPL-3.0-only
Group:          Video
Packager:       Vladimir Kalyuzhin
Source0:        camera-recorder-%{version}.tar.gz
BuildArch:      x86_64
Requires:       python3
Requires:       python3-module-pygobject3
Requires:       libgtk4
Requires:       libgtk4-gir
Requires:       gstreamer1.0
Requires:       libgstreamer1.0-gir
Requires:       libgst-plugins1.0-gir
Requires:       gst-plugins-base1.0
Requires:       gst-plugins-good1.0
Requires:       gst-plugins-bad1.0
Requires:       gst-plugins-ugly1.0
Requires:       gst-libav
Requires:       gst-plugin-gtk4
Requires:       python3-module-numpy
Requires:       python3-module-opencv

%description
Camera Recorder показывает изображение с веб-камеры и записывает MP4
(H.264/HEVC) со звуком. Интерфейс GTK4, обработка GStreamer, управление
фокусом через V4L2. Размытие фона включается при наличии OpenCV и модели.

%prep
%setup -q

%build

%install
rm -rf %{buildroot}
install -d %{buildroot}%{_datadir}/camera-recorder
cp -a camera_recorder models data %{buildroot}%{_datadir}/camera-recorder/
cp -a docs README.md LICENSE THIRD_PARTY_NOTICES.md LICENSES %{buildroot}%{_datadir}/camera-recorder/ 2>/dev/null || true
if [ -d vendor ]; then
    cp -a vendor %{buildroot}%{_datadir}/camera-recorder/vendor
fi
install -d %{buildroot}%{_bindir}
install -m 755 packaging/camera-recorder %{buildroot}%{_bindir}/camera-recorder
install -Dm644 data/camera-recorder.desktop %{buildroot}%{_datadir}/applications/camera-recorder.desktop
install -Dm644 data/camera-recorder.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/camera-recorder.svg

%files
%{_bindir}/camera-recorder
%{_datadir}/camera-recorder
%{_datadir}/applications/camera-recorder.desktop
%{_datadir}/icons/hicolor/scalable/apps/camera-recorder.svg

%changelog
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.2.5-alt1
- Универсальная работа в GNOME, KDE Plasma и XFCE4 (X11 и Wayland)
- Дружелюбная диагностика зависимостей PyGObject/GTK4/GStreamer/GstApp
- Поддержка ALSA как резервного источника звука
- Совместимость с GTK 4.0: резервный выбор каталога через FileChooserNative
- Улучшены диагностика, обработка ошибок записи и зависимости пакетов
* Mon Dec 14 2026 Camera Recorder contributors 0.2.4-alt1
- Минималистичный режим: перемещение за свободную область и авторазмер под видео
- Адаптивные состояния интерфейса для больших/средних/компактных окон
- Улучшение размытия: мягкая маска, cv2.blendLinear, настройка мягкости
- Скругление содержимого окна и обновлённые тесты
