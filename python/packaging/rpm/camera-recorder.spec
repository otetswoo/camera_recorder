%global appid io.github.otetswoo.camerarecorder

Name:           camera-recorder
Version:        0.6.0
Release:        alt1
Summary:        Запись видео с веб-камеры
License:        GPL-3.0-only
Group:          Video
Packager:       Vladimir Kalyuzhin
Source0:        camera-recorder-%{version}.tar.gz
BuildArch:      x86_64
Requires(post): /usr/bin/gtk4-update-icon-cache
Requires(post): /usr/bin/update-desktop-database
Requires:       python3
Requires:       python3-module-pygobject3
Requires:       python3-module-numpy
Requires:       python3-module-opencv
Requires:       libgtk4
Requires:       icon-theme-hicolor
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

%description
Camera Recorder показывает изображение с веб-камеры и записывает MP4/MKV/WebM
(H.264/HEVC/VP9) со звуком, поддерживает три профиля и ручной выбор режима камеры. Интерфейс GTK4, обработка GStreamer, управление
фокусом через V4L2. Размытие фона включается при наличии OpenCV и модели.

%prep
%setup -q

%build

%install
rm -rf %{buildroot}
install -d %{buildroot}%{_datadir}/camera-recorder
cp -a camera_recorder models data %{buildroot}%{_datadir}/camera-recorder/
cp -a docs README.md LICENSE THIRD_PARTY_NOTICES.md LICENSES %{buildroot}%{_datadir}/camera-recorder/ 2>/dev/null || true
install -d %{buildroot}%{_bindir}
install -m 755 packaging/camera-recorder %{buildroot}%{_bindir}/camera-recorder
install -Dm644 data/%{appid}.desktop %{buildroot}%{_datadir}/applications/%{appid}.desktop
install -Dm644 data/%{appid}.metainfo.xml %{buildroot}%{_datadir}/metainfo/%{appid}.metainfo.xml
install -d %{buildroot}%{_datadir}/icons/hicolor
cp -a data/icons/hicolor/. %{buildroot}%{_datadir}/icons/hicolor/
install -d %{buildroot}%{_datadir}/pixmaps
ln -s ../icons/hicolor/256x256/apps/%{appid}.png %{buildroot}%{_datadir}/pixmaps/%{appid}.png

%files
%{_bindir}/camera-recorder
%{_datadir}/camera-recorder
%{_datadir}/applications/%{appid}.desktop
%{_datadir}/metainfo/%{appid}.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/%{appid}.svg
%{_datadir}/icons/hicolor/symbolic/apps/%{appid}-symbolic.svg
%{_datadir}/icons/hicolor/*/apps/%{appid}.png
%{_datadir}/pixmaps/%{appid}.png

%post
# Однократная миграция ресурсов прежнего Application ID.
rm -f %{_datadir}/applications/org.camera_recorder.CameraRecorder.desktop
rm -f %{_datadir}/icons/hicolor/scalable/apps/org.camera_recorder.CameraRecorder.svg
rm -f %{_datadir}/icons/hicolor/*/apps/org.camera_recorder.CameraRecorder.png
rm -f %{_datadir}/icons/hicolor/symbolic/apps/org.camera_recorder.CameraRecorder-symbolic.svg
if [ -x %{_bindir}/gtk4-update-icon-cache ]; then
    %{_bindir}/gtk4-update-icon-cache --force --quiet --include-image-data %{_datadir}/icons/hicolor >/dev/null 2>&1 || rm -f %{_datadir}/icons/hicolor/icon-theme.cache
elif [ -x %{_bindir}/gtk-update-icon-cache ]; then
    %{_bindir}/gtk-update-icon-cache --force --quiet --include-image-data %{_datadir}/icons/hicolor >/dev/null 2>&1 || rm -f %{_datadir}/icons/hicolor/icon-theme.cache
fi
if [ -f %{_datadir}/icons/hicolor/icon-theme.cache ] && ! grep -a -q '%{appid}' %{_datadir}/icons/hicolor/icon-theme.cache; then
    rm -f %{_datadir}/icons/hicolor/icon-theme.cache
fi
if [ -x %{_bindir}/update-desktop-database ]; then
    %{_bindir}/update-desktop-database -q %{_datadir}/applications >/dev/null 2>&1 || :
fi

%postun
if [ -x %{_bindir}/gtk4-update-icon-cache ]; then
    %{_bindir}/gtk4-update-icon-cache --force --quiet --include-image-data %{_datadir}/icons/hicolor >/dev/null 2>&1 || rm -f %{_datadir}/icons/hicolor/icon-theme.cache
elif [ -x %{_bindir}/gtk-update-icon-cache ]; then
    %{_bindir}/gtk-update-icon-cache --force --quiet --include-image-data %{_datadir}/icons/hicolor >/dev/null 2>&1 || rm -f %{_datadir}/icons/hicolor/icon-theme.cache
fi
if [ -x %{_bindir}/update-desktop-database ]; then
    %{_bindir}/update-desktop-database -q %{_datadir}/applications >/dev/null 2>&1 || :
fi

%changelog
* Mon Dec 28 2026 Vladimir Kalyuzhin 0.6.0-alt1
- Добавлены режимы «Две камеры» и «Скринкаст»: маски фронтальной камеры, веб-камера в углу экрана, обратный отсчёт и экспорт GIF
- Добавлен системный трей StatusNotifierItem с иконками для светлой и тёмной темы, меню управления записью и обновлением иконки
- Минимальный режим масштабируется от 5 до 100 процентов экрана, элементы интерфейса уменьшаются пропорционально
- Качество записи настраивается отдельно для режимов одной камеры, двух камер и скринкаста
- Улучшена работа микрофона со старым PulseAudio/XFCE4, исправлено открытие папки записей и артефакты скринкаста
* Fri Dec 25 2026 Vladimir Kalyuzhin 0.5.0-alt1
- Исправлена индикация состояния микрофона в главном окне: включённый микрофон отображается как активный, громкий звук сопровождается заметной индикацией работы
- Переключатели в настройках возвращены к нативному виду GNOME
- В названия разделов настроек добавлены иконки, соответствующие каждому разделу
- Исправлена клавиша «Пробел» после закрытия окна настроек: снова запускает и останавливает запись
- В описании проекта и релизных заметках формулировка о стиле интерфейса заменена на «современный дизайн»
* Thu Dec 24 2026 Vladimir Kalyuzhin 0.4.0-alt1
- Добавлены запуск и остановка записи клавишей «Пробел» в главном окне и минималистичном режиме
- Обновлена документация (README, docs/usage)
* Fri Dec 18 2026 Vladimir Kalyuzhin 0.3.2-alt1
- Исправлено зависание при выборе профиля в окне настроек: обновление DropDown вынесено из notify::selected, быстрые выборы объединяются до последнего
- Добавлена пользовательская интеграция AppImage в install.sh (ярлык, иконки hicolor, SHA-256, обновление без root)
- Усилена проверка кэша иконок hicolor в RPM; локатор приложения и AppRun используют XDG_DATA_DIRS
* Fri Dec 18 2026 Vladimir Kalyuzhin 0.3.1-alt1
- Локализация интерфейса на русский и английский языки (ru/en), автоопределение языка и выбор языка в настройках
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.3.0-alt5
- Кэш иконок hicolor обновляется штатной для ALT командой gtk4-update-icon-cache --include-image-data
- Добавлен homepage в AppStream metainfo
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.3.0-alt4
- Единый Application ID io.github.otetswoo.camerarecorder, AppStream metainfo и symbolic-иконка
- Информационный блок потока в правом верхнем углу главного окна, без отдельного окна
- Свободное изменение размеров и адаптивная компоновка по ширине и высоте
- Миграция и удаление устаревших desktop-файлов и иконок
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.3.0-alt3
- Окно диагностики потока, компактный индикатор микрофона, зависимости размытия OpenCV/NumPy для RPM
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.3.0-alt2
- Информационный блок записи перенесён в верхний левый угол главного окна
- Блок управления записью сокращён до кнопки, индикатора записи и индикатора звука
- Устранена фиксация минимального размера минималистичного окна
- Пакет обновляет кэш иконок hicolor и базу desktop-файлов при установке/удалении
* Wed Dec 16 2026 Vladimir Kalyuzhin 0.3.0-alt1
- Три профиля записи: Минимальный, Стандарт, Высокое качество
- Исправлено фактическое переключение режимов камеры с проверкой negotiated caps
- Ручной выбор разрешения и FPS, формата входного потока, кодека, битрейта и контейнера
- Контейнеры MP4, MKV, WebM; H.264, H.265, VP9, Opus
- Схема настроек v2 с миграцией и отдельными настройками камер
- Расширенная диагностика и обновлённый интерфейс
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
