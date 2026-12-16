# Camera Recorder

Camera Recorder is a Linux desktop application for previewing a webcam, recording MP4 video
(H.264/HEVC) with AAC audio, and controlling V4L2 focus. The user interface is built with GTK4,
media processing uses GStreamer, and the application is written in Python 3 with PyGObject.

The application uses standard GTK4/GDK APIs and is intended for GNOME, KDE Plasma and XFCE4 on
both X11 and Wayland. GDK selects the backend automatically; the application never forces
`GDK_BACKEND`.

The environment verified in this repository is **ALT Workstation 11.2, GNOME 48, Wayland,
x86_64**; X11 behavior was checked only through XWayland when an X11 backend was forced
externally by the test harness. Native Xorg, KDE Plasma, XFCE4 and ALT Education 11.2 were not
available in the test environment and remain unverified.

Current source version: **0.3.0**. Project: <https://github.com/otetswoo/camera_recorder>. See [CHANGELOG.md](CHANGELOG.md) and
[README.ru.md](README.ru.md) (Russian version).

## Features

- V4L2 camera discovery through sysfs and GStreamer; stable device IDs based on VID/PID/serial
  when available, without hard-coding `/dev/videoN`.
- Camera switching and supported video-mode enumeration, quality profiles, H.264/HEVC recording
  to MP4.
- Optional audio recording (AAC) from a selected microphone, with 0–200 % gain and a level meter.
  PulseAudio, PipeWire (Pulse compatibility) and ALSA inputs are supported through GStreamer.
- Preview through `gtk4paintablesink`, with an `appsink` fallback.
- V4L2 autofocus and manual focus with a background worker, generation checks and timeouts.
- Minimalist mode (F11, exit with Esc), adaptive controls and window sizing for 16:9, 4:3 and
  other supported aspect ratios.
- Optional background blur using the bundled MediaPipe Selfie Segmentation ONNX model with
  OpenCV DNN or ONNX Runtime.
- Per-camera settings stored in `$XDG_CONFIG_HOME/camera-recorder/config.json`.
- Diagnostics: `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`,
  `--gui-selftest`; self-tests accept `--with-audio`. Diagnostics work without a GUI and report
  missing components with actionable package names.

## Screenshots

No suitable, non-personal UI screenshots are included in this repository. The interface has been
checked with the GUI self-test; camera frames and test recordings are kept out of the public
source tree.

## Supported cameras and functions

The following functions were verified on the target platform with two USB cameras:

| Function | Verified state |
|---|---|
| Camera discovery and switching | Verified with two USB V4L2 cameras |
| Preview and recording | H.264/HEVC MP4, including recording with audio |
| Audio | AAC recording with USB and integrated microphones |
| Focus | Autofocus and manual V4L2 focus on one camera; another camera without focus controls |
| Background blur | Preview and recording with the bundled ONNX model |
| Minimalist mode and adaptive layout | Verified by GUI self-test; mouse drag has unit-level coverage only |

V4L2/UVC cameras in general are expected to work, but only the two test cameras are confirmed.
Camera models, serial numbers and per-machine device paths are not published.

## Technology stack

- Python 3.12 (supported minimum: Python 3.10), PyGObject 3.50
- GTK 4.20 (minimum supported GTK 4.0; `Gtk.FileDialog` has a `Gtk.FileChooserNative`
  fallback), GStreamer 1.26
- V4L2 ioctls through Python `ctypes`/`fcntl`
- PulseAudio/PipeWire and ALSA audio sources, GStreamer AAC encoding and `mp4mux`
- Optional blur stack: NumPy, OpenCV (DNN) and/or ONNX Runtime
- Bundled model: MediaPipe Selfie Segmentation ONNX, Apache-2.0

## System requirements

- Verified environment: **ALT Workstation 11.2, GNOME 48, Wayland, x86_64**
- Python 3.10+ with PyGObject (`python3-module-pygobject3` in ALT, `python3-gi` in
  Debian/Ubuntu) and GObject Introspection typelibs
- GTK4 runtime **and** `Gtk-4.0`/`Gdk-4.0` typelibs (`libgtk4-gir` in ALT;
  `gir1.2-gtk-4.0` in Debian/Ubuntu). The GTK4 runtime library alone is not sufficient.
- GStreamer 1.20+ (verified with 1.26.10) with Gst-1.0 and GstApp-1.0 typelibs
  (`libgstreamer1.0-gir` and `libgst-plugins1.0-gir` in ALT;
  `gir1.2-gstreamer-1.0` and `gir1.2-gst-plugins-base-1.0` in Debian/Ubuntu), base,
  good, bad, ugly and libav plugins, plus `gst-plugin-gtk4` for `gtk4paintablesink`
- H.264/HEVC encoders available through GStreamer (software and/or VA-API)
- V4L2 access to `/dev/video*`; the user must normally be in the `video` group
- Optional: NumPy and OpenCV (or ONNX Runtime) for background blur

## Installation on ALT Linux

Published binary releases and a remote package repository are not provided in GitHub Releases;
build packages locally from the source tree. Install the system dependencies with ALT's package
manager:

```sh
sudo apt-get install python3 python3-module-pygobject3 libgtk4 libgtk4-gir \
  libgstreamer1.0-gir libgst-plugins1.0-gir gstreamer1.0 gst-plugins-base1.0 \
  gst-plugins-good1.0 gst-plugins-bad1.0 gst-plugins-ugly1.0 gst-libav gst-plugin-gtk4
```

For background blur, also install `python3-module-numpy` and `python3-module-opencv`.
After building a package locally, install the RPM with the ALT package manager (`epm` or
`apt-get`) or install the Flatpak bundle with `flatpak install --user <bundle>`. RPM and DEB
artifacts produced during preparation were unpacked and checked, not installed system-wide.

The Debian/Ubuntu package depends on `python3`, `python3-gi`, `gir1.2-gtk-4.0`,
`gir1.2-gstreamer-1.0`, `gir1.2-gst-plugins-base-1.0`, GStreamer base/good/bad/ugly/libav
plugins; it has no GNOME or KDE dependency. `gstreamer1.0-gtk4` is recommended for the
fastest preview path; without it the application uses its `appsink` preview fallback.

## Running from source

```sh
cd python
python3 -m camera_recorder
```

Useful commands:

```sh
python3 -m camera_recorder --version
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
```

If OpenCV/ONNX Runtime are not installed system-wide, place the optional blur dependencies in
`python/.blur-deps` (for example with `python3 -m pip install --target .blur-deps numpy
opencv-python-headless onnxruntime`) or pass `CAMERA_RECORDER_VENDOR`. The application checks
for the bundled model and reports why blur is unavailable if a dependency is missing.

## Settings

The Settings window controls the camera, recording and audio options: quality profile,
resolution (including validated custom width/height), frame rate, input format, video codec,
bitrate, container, microphone selection and gain, audio codec and bitrate, output folder,
encoder, focus, background blur, and the inline stream-information block. Settings are stored in
`$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`)
and restored on the next start; `--reset-config` explicitly resets them.

## Building

RPM, DEB and AppImage:

```sh
./python/scripts/build-all.sh
```

The script needs `rpmbuild`, `dpkg-deb`, Python 3, and an `appimagetool` executable
(default path: `build/appimage-tools/appimagetool-x86_64.AppImage`; override with
`APPIMAGETOOL`). It does not install packages into the system. Artifacts are written to `dist/`:

- `camera-recorder-0.3.0-alt5.x86_64.rpm`
- `camera-recorder_0.3.0_amd64.deb`
- `camera-recorder-0.3.0-x86_64.AppImage`

DEB and AppImage include the optional vendor directory if `python/.blur-deps` exists.
The AppImage intentionally does not bundle GTK4, PyGObject/GIR typelibs or GStreamer: it uses
the system Python/GTK/GStreamer stack and requires those dependencies on the target system
(see the preflight message and diagnostics). This avoids ABI conflicts with the host's GDK
backend and GStreamer plugins, but means an AppImage is not self-contained on a minimal system
without GTK4; use the RPM/DEB or Flatpak bundle on such systems.

Flatpak:

```sh
./python/scripts/build-flatpak.sh
```

This script requires `flatpak` and the `org.gnome.Platform//48` runtime. It writes
`dist/camera-recorder-0.3.0.flatpak`. The sandbox uses Wayland with X11 fallback, PulseAudio
socket for the microphone, `--device=all` for V4L2 `/dev/video*` (Flatpak has no separate V4L2
permission), and `--filesystem=xdg-videos`. Camera portal access is not used by GStreamer
`v4l2src`; without `--device=all` or a working portal, camera access is unavailable and the
application reports an error instead of crashing.

## Testing

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
```

The default suite includes unit tests for dependency detection, GDK backend classification
(X11/Wayland/XWayland), diagnostics degradation without GStreamer, and audio source factories.
Hardware and GUI self-tests remain explicit and never report unavailable hardware as passed.

The default test suite skips hardware tests unless `CAMERA_RECORDER_HW=1` is set. GUI tests also
skip when no graphical session is available. If `pytest` is not installed system-wide, the
project-local fallback is:

```sh
PYTHONPATH=python/.test-deps python3 -m pytest -q
```

CI runs syntax checks, repository structure checks, pytest and a headless GUI test session on
Ubuntu with GTK4, GStreamer and pytest dependencies. Hardware-dependent behavior is never
replaced with a synthetic pass; unavailable hardware is reported as skipped.

## Limitations and known issues

- 0.3.0 has not been declared a final release and no GitHub Release or binary package
  asset has been published. Visual background-blur verification with a person in frame has
  not been performed.
- Native Xorg (without XWayland), KDE Plasma, XFCE4 and ALT Education 11.2 are not installed in
  the test environment. Their compatibility is addressed in code and package metadata, but those
  combinations remain unverified until tested on the target machines.
- Actual mouse dragging of the minimalist window in GNOME Wayland is not automated; unit tests
  cover the `Gdk.Toplevel.begin_move` predicate and call path.
- 4:3 and aspect-ratio changes on real cameras were verified only by unit tests in the
  preparation environment; the available camera stream is 16:9.
- Manual window resizing across all adaptive ranges and the `tiny` state were not tested with a
  mouse. Outer window corners depend on the compositor.
- Auto-hide of the panel and a "Fill" mode were not implemented.
- The RPM relies on system NumPy/OpenCV for blur; in the preparation environment those packages
  were not installed system-wide.
- Generic camera compatibility, long recordings, USB reconnection, microphone hot-unplug and
  A/V synchronization require validation on the target hardware.
- AppImage relies on system GTK4/GStreamer/PyGObject typelibs; it is not a fully self-contained
  bundle. Flatpak camera access uses broad `--device=all` because a V4L2 portal path is not
  available to GStreamer `v4l2src`.

## License

Camera Recorder's own source code is licensed under **GNU GPL v3.0 only**
(SPDX: `GPL-3.0-only`). The full official license text is in [LICENSE](LICENSE).
Project author: Vladimir Kalyuzhin. The bundled MediaPipe Selfie Segmentation model remains
Apache-2.0; its full text is in `LICENSES/Apache-2.0.txt`.

## Third-party components

Third-party libraries, tools, and the bundled ONNX model are listed with versions, licenses,
sources and distribution status in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). System
libraries (GTK, GStreamer, PyGObject) are not bundled in the source repository or in the RPM.
Optional Python wheels bundled into DEB/AppImage/Flatpak retain their own licenses.

## Documentation and feedback

- [README.ru.md](README.ru.md) — Russian README
- [python/README.md](python/README.md) — developer notes
- [python/docs/architecture-python.md](python/docs/architecture-python.md) — architecture
- [python/docs/report-0.2.4.md](python/docs/report-0.2.4.md) — 0.2.4 verification report
- [python/docs/report-0.2.3.md](python/docs/report-0.2.3.md) — 0.2.3 report
- [CHANGELOG.md](CHANGELOG.md) — version history
- [CONTRIBUTING.md](CONTRIBUTING.md) — development rules
- [SECURITY.md](SECURITY.md) — vulnerability reporting
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) — third-party notices

Bug reports and feature requests should be submitted through [GitHub Issues](https://github.com/otetswoo/camera_recorder/issues).
Security issues must not be reported in public issues; follow [SECURITY.md](SECURITY.md).


---

## Version 0.3.0: profiles, camera modes and manual settings

- **Three built-in profiles:** Minimal (smallest supported camera resolution, gentle FPS, low bitrate, H.264), Standard (around 720p at 25 FPS, H.264, moderate bitrate), High quality (maximum camera resolution/FPS, higher bitrate, H.265 when an encoder is available).
- **Camera mode switching:** the main window exposes mode, resolution, FPS and input-format selectors (YUYV/MJPG and others). The pipeline is rebuilt in the background and GStreamer negotiated caps are verified before a mode is shown as active. Mode, profile and camera changes are blocked during recording with an explanation.
- **Manual selection:** every camera-supported resolution, dependent FPS values and input formats are selectable; "Custom resolution…" validates manual width/height against the camera's real mode list. Manual changes keep the selected profile marked as modified; selecting the built-in profile again restores its defaults.
- **Advanced settings:** video codec (auto/H.264/H.265/VP9/AV1), video bitrate, container (MP4/MKV/WebM), audio codec (AAC/Opus), audio bitrate, microphone, gain, audio on/off, output folder, encoder, blur and focus. Incompatible combinations are rejected or substituted with a warning.
- **Formats:** H.264/HEVC in MP4/MKV, VP9 in WebM/MKV, AV1 in WebM/MKV only when a working encoder exists; MJPEG is an input format only. Encoder availability is checked through GStreamer.
- **Settings persistence:** `~/.config/camera-recorder/config.json` (respecting `XDG_CONFIG_HOME`), schema v2, atomic write via temporary file, migration of legacy profiles (`small`/`economy` → `minimal`, `balanced` → `standard`, `max` → `high`), per-camera settings keyed by stable camera ID. Reset: `camera-recorder --reset-config` (explicitly overwrites the configuration).
- **Recording status:** elapsed time, file size, resolution/FPS, codec, measured current bitrate, estimated size per hour and audio state.
- **Headless diagnostics:** `camera-recorder --diagnostics` and `python3 -m camera_recorder --diagnostics` report versions, GTK4/typelib, session, GStreamer, codecs, muxers, cameras with resolutions/FPS/formats, audio devices and optional components; they degrade gracefully without GTK4, camera or optional codecs.
- **Troubleshooting:** if a mode cannot be applied, choose an available one from the refreshed list; for `Namespace Gtk not available for version 4.0` install `libgtk4-gir` (ALT) or `gir1.2-gtk-4.0` (Debian); run `python3 -m camera_recorder` from `python/` or with `PYTHONPATH`. On ALT Linux prefer the RPM package.



### UI and integration update 0.3.0

- The floating recording-parameters menu has been removed from the main screen. The main window now focuses on camera selection, preview, a compact current-mode line, recording, elapsed time, file size and audio state.
- All recording settings remain available in the Settings window: profile, resolution (including validated manual entry of a supported resolution), FPS, camera input format, video codec, bitrate, container, microphone, audio on/off, audio codec, audio bitrate and output folder.
- A compact **About** section was added at the bottom of Settings with the application name, version from the single source `camera_recorder.__version__`, description and a GitHub link when a project URL is present in project metadata.
- Icon, desktop file, AppStream metainfo and Flatpak manifest use one `Application ID`: `io.github.otetswoo.camerarecorder`. Files: `io.github.otetswoo.camerarecorder.desktop`, `io.github.otetswoo.camerarecorder.metainfo.xml`, and `hicolor/{scalable,256x256,128x128,64x64,48x48}/apps/io.github.otetswoo.camerarecorder.{svg,png}` plus `hicolor/symbolic/apps/io.github.otetswoo.camerarecorder-symbolic.svg`. GTK `application_id`, `prgname`, default icon name and X11 `WM_CLASS` are consistent (`io.github.otetswoo.camerarecorder`).
- RPM, DEB, Flatpak and AppImage scripts install resources into standard `hicolor` and `applications` paths.


### Main screen and icon fix (0.3.0 update)

- The main window has no artificial size requests tied to the camera resolution; `Gtk.Picture` uses `can-shrink=True` and `ContentFit.CONTAIN`, the window resizes freely during preview and recording, and switching modes or camera resolutions does not resize the window automatically. Adaptive states are chosen from actual width and height (1024×600, 800×450, 640×360, 480×270, 420×236); long labels are shortened with a full tooltip and secondary lines collapse on compact heights.
- Main screen: the recording information block moved to the top-left corner and shows container/extension, codec, resolution, FPS, size, time, bitrate, hourly estimate and audio state. The control block now contains only the record button, video recording indicator and microphone/level indicator. Profile and floating panel were removed from the main screen; all parameters remain in Settings.
- Icon: RPM and DEB install icons into the `hicolor` theme and update the icon cache and desktop database through package scripts without a full system refresh. GTK Application ID, desktop filename, AppStream launchable and icon name all match (`io.github.otetswoo.camerarecorder`); on X11 `StartupWMClass=io.github.otetswoo.camerarecorder` matches the measured `WM_CLASS`.


### Stream diagnostics, microphone indicator and blur (0.3.0 update)

- Settings include **Show stream information** (off by default). It shows or hides the existing info block inside the main window in the top-right corner of the preview area, immediately and in both preview and recording modes; the choice is persisted. The block shows camera, actual resolution/FPS/input format, negotiated caps (when space allows), codec, container and extension, file size, recording time, current bitrate and audio state; unknown values are shown as `—`. No separate window, application or Dock icon is created.
- The long audio level bar was replaced by a compact microphone icon with CSS states: off (grey), enabled/idle (blue), audio activity (accent/filled), audio device error (red). It uses the existing level stream with a threshold and 0.35 s hold; activity is never simulated. Minimal mode uses the same icon.
- Blur is restored in RPM via explicit `python3-module-opencv` and `python3-module-numpy` dependencies, while DEB/Flatpak/AppImage bundle vendor dependencies. If components are unavailable the saved blur preference is preserved and the settings window explains why. Blur applies immediately, works in normal/minimal modes and persists across starts.
