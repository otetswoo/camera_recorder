# Flatpak

Артефакт: `dist/camera-recorder-0.2.4.flatpak` (собран, установлен пользователем,
`flatpak run org.camera_recorder.CameraRecorder --version` → 0.2.4).

Сборка: `python/scripts/build-flatpak.sh`. Используется org.gnome.Platform//48
одновременно как SDK и runtime (чистый Python, компиляции нет), потому что
org.gnome.Sdk//48 не удалось скачать из-за медленного зеркала. В bundle
включены `numpy`, `cv2`, `onnxruntime` и `opencv_python_headless.libs` из
`python/.blur-deps`.

Разрешения:
- `--socket=wayland`, `--socket=fallback-x11`, `--share=ipc`, `--device=dri`;
- `--device=all` — доступ к `/dev/video*`; отдельного V4L2-разрешения Flatpak нет,
  поэтому это широкое разрешение;
- `--socket=pulseaudio`, `--filesystem=xdg-videos`, portal Desktop;
- `--socket=session-bus` — нужен Gtk.Application/GDBus (без него GUI self-test
  падал с ServiceUnknown);
- `PYTHONPATH` включает `/app/share/camera-recorder/vendor`.

Проверено: обе камеры и микрофоны, диагностика, GUI self-test (HEVC, настройки),
фокус (auto off → 300 → auto on), размытие доступно (ONNX Runtime), запись
3 с с blur и USB-звуком. Не проверены: сохранение в host-каталог `xdg-videos`,
визуальный предпросмотр во время записи в Flatpak, синхронизация A/V, человек
в кадре. `x265enc`/`x264enc` в runtime отсутствуют; доступны `vah265enc`/
`vah264enc`.
