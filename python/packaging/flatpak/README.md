# Flatpak

[Русский](#русский) / [English](#english)

## Русский

Артефакт: `dist/camera-recorder-0.5.0.flatpak` (собран через
`python/scripts/build-flatpak.sh`; установка в систему в этой задаче не
выполнялась). Проверка выполнялась в каталоге сборки командой
`flatpak build build/flatpak-0.5.0 ...`.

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

Проверено на сборке 0.3.0 в `flatpak build`: `--version` → 0.3.0, `--diagnostics` (камера,
микрофон, GstApp, HEVC/H.264/AAC, нативный Wayland), GUI self-test (`ok=true`,
минималистичный режим, полноэкранный режим, запись HEVC, настройки). В runtime
отсутствуют `x264enc`/`x265enc` (доступны VA-API и OpenH264), поэтому запись
проверялась через `vah265enc`; звук в Flatpak GUI self-test не проверялся в
этом запуске. Не проверены: реальный `flatpak run` после установки,
сохранение в host-каталог `xdg-videos`, отключение камеры/микрофона во время
записи, синхронизация A/V, человек в кадре при размытии. Camera Portal не
используется GStreamer `v4l2src`; без `--device=all` камера недоступна.

## English

Artifact: `dist/camera-recorder-0.5.0.flatpak` (built with
`python/scripts/build-flatpak.sh`; installation into the system was not
performed in this task). Verification was performed in the build directory with
`flatpak build build/flatpak-0.5.0 ...`.

The build uses `org.gnome.Platform//48` both as SDK and as runtime:
the application is entirely in Python and is not compiled. The runtime contains
PyGObject, GTK 4.18.6, GStreamer 1.24.12, GstApp-1.0,
`gtk4paintablesink`, `vah265enc`, `vah264enc`, `openh264enc` and `avenc_aac`.
When `python/.blur-deps` is present, the bundle includes `numpy`, `cv2`,
`onnxruntime` and `opencv_python_headless.libs`.

Permissions (`finish-args`):
- `--socket=wayland`, `--socket=fallback-x11`, `--share=ipc`, `--device=dri`;
- `--device=all` — access to `/dev/video*`; there is no separate V4L2
  permission in Flatpak, so this is a broad permission;
- `--socket=pulseaudio`, `--filesystem=xdg-videos`, Desktop portal;
- `--socket=session-bus` — required for `Gtk.Application`/GDBus;
- `PYTHONPATH` includes `/app/share/camera-recorder/vendor`.

Verified on the 0.3.0 build in `flatpak build`: `--version` → 0.3.0, `--diagnostics` (camera,
microphone, GstApp, HEVC/H.264/AAC, native Wayland), GUI self-test (`ok=true`,
minimal mode, fullscreen mode, HEVC recording, settings). The runtime
lacks `x264enc`/`x265enc` (VA-API and OpenH264 are available), so recording
was verified via `vah265enc`; audio in the Flatpak GUI self-test was not checked in
this run. Not verified: an actual `flatpak run` after installation,
saving into the host `xdg-videos` directory, disabling the camera/microphone during
recording, A/V synchronisation, a person in frame during blur. The Camera Portal is not
used by GStreamer `v4l2src`; without `--device=all` the camera is unavailable.
