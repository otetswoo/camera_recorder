[README](../README.md) · [Install](install.md) · [Usage](usage.md) · [Building](building.md) · [Troubleshooting](troubleshooting.md) · English · [Русский](ru/building.md)

# Building from source

This page lists the full requirements, verified platforms, build commands, source checks and developer documentation.

## Requirements and supported platforms

The configuration verified in the available test environment is **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**. The environment had GTK 4.20.3, GStreamer 1.26.10, Python 3.12.13 and PyGObject 3.50.0.

| Area | Verification status |
|---|---|
| Wayland on GNOME 48 | Verified on ALT Workstation 11.2 |
| X11 | Tested only through XWayland when an X11 backend was forced externally by the test harness; native Xorg is unverified |
| KDE Plasma, XFCE4, ALT Education 11.2 | Not verified in the available test environment |
| Camera discovery, mode switching, preview and recording | Verified in development on V4L2/UVC hardware; the exact camera set is hardware-dependent |
| Recording with audio | Verified with the available microphone and AAC output |
| V4L2 focus | Supported for cameras that expose autofocus or absolute focus controls; availability depends on the camera |
| Background blur | Implemented with the bundled ONNX model and OpenCV DNN or ONNX Runtime; visual verification with a person in frame has not been performed |
| Minimalist mode and adaptive layout | Covered by the GUI self-test; mouse dragging and resizing have limited manual verification |

The application uses standard GTK4/GDK APIs and does not force `GDK_BACKEND`; GDK selects Wayland or X11 automatically. Generic V4L2/UVC cameras are expected to work, but individual camera models and device-specific behavior are not guaranteed. Camera models, serial numbers and machine-specific device paths are not published.

Environment requirements:

- Python 3.10 or newer (verified with Python 3.12.13) and PyGObject.
- GTK4 runtime **and** the `Gtk-4.0`/`Gdk-4.0` GObject Introspection typelibs. The GTK4 runtime library alone is not sufficient.
  - ALT Linux: `libgtk4`, `libgtk4-gir`
  - Debian/Ubuntu: `gir1.2-gtk-4.0`
- GStreamer 1.20 or newer (verified with 1.26.10) with the `Gst-1.0` and `GstApp-1.0` typelibs and base, good, bad, ugly and libav plugin sets.
  - ALT Linux: `gstreamer1.0`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir`, `gst-plugins-base1.0`, `gst-plugins-good1.0`, `gst-plugins-bad1.0`, `gst-plugins-ugly1.0`, `gst-libav`
  - Debian/Ubuntu: `gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-plugins-bad`, `gstreamer1.0-plugins-ugly`, `gstreamer1.0-libav`
- `gst-plugin-gtk4` (ALT Linux) or `gstreamer1.0-gtk4` (Debian/Ubuntu) is recommended for the faster `gtk4paintablesink` preview path. Without it, the application uses the `appsink` fallback.
- Working GStreamer encoders and parsers for the selected output format. The required plugins depend on the chosen video codec, audio codec and container; `--diagnostics` and `--verify-encoders` show what is available on the system.
- V4L2 access to `/dev/video*`. The user normally needs membership in the `video` group.
- Optional background blur: NumPy and either OpenCV (with ONNX DNN support) or ONNX Runtime. The bundled model is in `python/models/`. If these components are missing, the application reports why blur is unavailable; other functions continue to work.
- The published GitHub releases contain packages for architecture `x86_64` only. The `install.sh` installer supports `x86_64` and `aarch64` provided that the release actually publishes a matching RPM.

On ALT Linux, install the system dependencies as administrator. Use `sudo` if it is configured, or run the same package-manager command as root (for example after `su -`):

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

For background blur, also install `python3-module-numpy` and `python3-module-opencv`.

## Building packages

To build RPM, DEB and AppImage:

```sh
./python/scripts/build-all.sh
```

The script needs `rpmbuild`, `dpkg-deb`, Python 3 and an executable `appimagetool` (default path `build/appimage-tools/appimagetool-x86_64.AppImage`; override with `APPIMAGETOOL`). It does not install packages into the system. Artifacts are written to `dist/` with names based on `<version>`, for example `camera-recorder-<version>-<release>.x86_64.rpm`, `camera-recorder_<version>_amd64.deb` and `camera-recorder-<version>-x86_64.AppImage`.

DEB and AppImage include the optional vendor directory only when `python/.blur-deps` exists. The AppImage uses the system Python/GTK/GStreamer stack and therefore requires those dependencies on the target system, as described in [AppImage](install.md#appimage).

## Building Flatpak

```sh
./python/scripts/build-flatpak.sh
```

The script needs `flatpak` and the `org.gnome.Platform//48` runtime and writes `dist/camera-recorder-0.4.0.flatpak`.

The Flatpak sandbox uses Wayland with X11 fallback, the PulseAudio socket for the microphone, `--device=all` for V4L2 `/dev/video*` (Flatpak has no separate V4L2 permission) and `--filesystem=xdg-videos`. Camera portal access is not used by GStreamer `v4l2src`; without `--device=all` or a working portal, camera access is unavailable and the application reports an error instead of crashing.

## Checking the source tree

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 python/scripts/check_repo.py
bash -n install.sh
```

The default suite contains unit tests for dependency detection, GDK backend classification (X11/Wayland/XWayland), diagnostics degradation without GStreamer, configuration migration, audio source selection and the installer, plus integration and GUI tests. Hardware tests are skipped unless `CAMERA_RECORDER_HW=1` is set; GUI tests are skipped when no graphical session is available. If `pytest` is not installed system-wide, the project-local fallback is:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI runs syntax checks, repository structure checks, `bash -n install.sh`, `pytest` and a headless GUI test session on Ubuntu with GTK4, GStreamer and pytest dependencies. Unavailable hardware is reported as skipped, never as a synthetic pass.

Before submitting changes, run these checks and read [CONTRIBUTING.md](../CONTRIBUTING.md).

## Developer documentation

- [python/README.md](../python/README.md) — developer notes
- [python/docs/architecture-python.md](../python/docs/architecture-python.md) — architecture
- [python/docs/report-0.2.4.md](../python/docs/report-0.2.4.md) — 0.2.4 verification report
- [python/docs/report-0.2.3.md](../python/docs/report-0.2.3.md) — 0.2.3 report
- [python/docs/research-blur-segmentation.md](../python/docs/research-blur-segmentation.md) — background blur research
- [python/packaging/flatpak/README.md](../python/packaging/flatpak/README.md) — Flatpak build and limitations

---

[Back to README](../README.md)
