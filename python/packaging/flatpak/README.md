# Flatpak

Артефакт: `dist/camera-recorder-0.2.5.flatpak` (собран через
`python/scripts/build-flatpak.sh`; установка в систему в этой задаче не
выполнялась). Проверка выполнялась в каталоге сборки командой
`flatpak build build/flatpak-0.2.5 ...`.

Сборка использует `org.gnome.Platform//48` одновременно как SDK и runtime:
приложение полностью на Python и не компилируется. Runtime содержит
PyGObject, GTK 4.18.6, GStreamer 1.24.12, GstApp-1.0,
`gtk4paintablesink`, `vah265enc`, `vah264enc`, `openh264enc` и `avenc_aac`.
В bundle при наличии `python/.blur-deps` включены `numpy`, `cv2`,
`onnxruntime` и `opencv_python_headless.libs`.

Разрешения (`finish-args`):
- `--socket=wayland`, `--socket=fallback-x11`, `--share=ipc`, `--device=dri`;
- `--device=all` — доступ к `/dev/video*`; отдельного V4L2-разрешения Flatpak
  нет, поэтому это широкое разрешение;
- `--socket=pulseaudio`, `--filesystem=xdg-videos`, portal Desktop;
- `--socket=session-bus` — нужен `Gtk.Application`/GDBus;
- `PYTHONPATH` включает `/app/share/camera-recorder/vendor`.

Проверено в `flatpak build`: `--version` → 0.2.5, `--diagnostics` (камера,
микрофон, GstApp, HEVC/H.264/AAC, нативный Wayland), GUI self-test (`ok=true`,
минималистичный режим, полноэкранный режим, запись HEVC, настройки). В runtime
отсутствуют `x264enc`/`x265enc` (доступны VA-API и OpenH264), поэтому запись
проверялась через `vah265enc`; звук в Flatpak GUI self-test не проверялся в
этом запуске. Не проверены: реальный `flatpak run` после установки,
сохранение в host-каталог `xdg-videos`, отключение камеры/микрофона во время
записи, синхронизация A/V, человек в кадре при размытии. Camera Portal не
используется GStreamer `v4l2src`; без `--device=all` камера недоступна.
