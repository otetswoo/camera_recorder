<p align="center">
  <img src="https://raw.githubusercontent.com/otetswoo/camera_recorder/main/python/data/icons/hicolor/scalable/apps/io.github.otetswoo.camerarecorder.svg" width="128" height="128" alt="Camera Recorder">
</p>

<h1 align="center">Camera Recorder</h1>

<p align="center">
  <b>Your camera in view. Your recording in a file.</b><br>
  Webcam preview and video recording with sound on Linux, built on GTK4 and GStreamer.
</p>

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a></p>

<p align="center">
  <a href="https://github.com/otetswoo/camera_recorder/releases/latest"><img src="https://img.shields.io/github/v/release/otetswoo/camera_recorder?style=flat-square&label=release" alt="Latest release"></a>
  <a href="https://github.com/otetswoo/camera_recorder/releases"><img src="https://img.shields.io/github/downloads/otetswoo/camera_recorder/total?style=flat-square&label=downloads" alt="Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-blue?style=flat-square" alt="License: GPL-3.0-only"></a>
  <a href="https://github.com/otetswoo/camera_recorder/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/otetswoo/camera_recorder/ci.yml?branch=main&style=flat-square&label=CI" alt="CI"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Linux-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux">
  <a href="docs/install.md"><img src="https://img.shields.io/badge/RPM-555?style=flat-square" alt="RPM package"></a>
  <a href="docs/install.md"><img src="https://img.shields.io/badge/DEB-555?style=flat-square&logo=debian&logoColor=white" alt="DEB package"></a>
  <a href="docs/install.md"><img src="https://img.shields.io/badge/Flatpak-555?style=flat-square&logo=flatpak&logoColor=white" alt="Flatpak bundle"></a>
  <a href="docs/install.md"><img src="https://img.shields.io/badge/AppImage-555?style=flat-square" alt="AppImage"></a>
  <a href="docs/building.md"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
</p>

## Download

<p align="center">
  <a href="https://github.com/otetswoo/camera_recorder/releases/latest"><img src="https://img.shields.io/badge/Download%20for%20Linux-ff9a3c?style=for-the-badge&logo=linux&logoColor=white" alt="Download for Linux"></a>
</p>

The latest release is [v0.6.0](https://github.com/otetswoo/camera_recorder/releases/tag/v0.6.0). Packages in it are built for `x86_64`:

- [RPM for ALT Linux](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0-alt1.x86_64.rpm)
- [DEB for Debian/Ubuntu](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder_0.6.0_amd64.deb)
- [Flatpak bundle](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/camera-recorder-0.6.0-x86_64.AppImage)
- [SHA256SUMS](https://github.com/otetswoo/camera_recorder/releases/download/v0.6.0/SHA256SUMS)

On ALT Linux, one line downloads the RPM from the latest release, checks it, and installs it with `apt-get`. Installing needs administrator rights (`sudo` or a root session):

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Run the same line again to update. `--check` checks the system and the availability of a matching RPM, `--version` prints the latest available version, `--help` lists the other modes. More in [docs/install.md](docs/install.md).

After installing, open **Camera Recorder** from the applications menu or run `camera-recorder`. Pick a camera and microphone, set the profile and output options in Settings, and press record. More in [docs/usage.md](docs/usage.md).

The AppImage is not fully self-contained: it uses the system Python, GTK4 and GStreamer stack. System dependencies for every package format are in [docs/building.md](docs/building.md).

## What it can do

**🪟 Interface**
- Modern design: the preview stays central, with a dark floating control capsule, restrained typography and an adaptive layout.
- Settings are split into 8 categories shown one page at a time; the **Interface** section holds language and appearance theme (Automatic / Light / Dark) and applies changes immediately.
- Unified modern window header for the main window, Settings and dialogs; light and dark themes switch without a restart.
- Recording duration timer in the control capsule and minimal panel; when recording stops, a popup shows **“File saved {path}”**.
- Mode switch in the header: **One camera**, **Two cameras**, **Screencast** and **Minimal mode**; the system tray menu provides Show window, Start/Stop recording and Quit, with separate light and dark theme icons.

**🎥 Camera**
- Finds V4L2 cameras through sysfs and GStreamer, with stable device IDs from VID/PID/serial data when available — no hard-coded `/dev/videoN`.
- Lists the camera's real modes: resolution, frame rate and input format (YUYV, MJPG and others). Custom width and height are checked against the same list.
- Switches cameras and modes; the choice is locked while recording.
- **Two cameras** mode with a main and a front camera, a swap button, and a front camera mask in rectangle, rounded rectangle or circle form, with six positions and size 10–60 %.
- **Screen capture** as a source: PipeWire portal on Wayland (GNOME, KDE Plasma and other portals) or X11 capture, with an optional corner webcam that can be disabled or configured separately.

**⚙️ Recording**
- Three profiles — **Minimal**, **Standard**, **High quality** — or manual resolution, frame rate, input format, video codec, bitrate, container, audio codec, encoder, microphone and output folder.
- MP4 (H.264 / H.265 + AAC), MKV (H.264 / H.265 / VP9 / AV1 + AAC or Opus) and WebM (VP9 / AV1 + Opus); the exact set depends on the installed GStreamer plugins. Incompatible combinations are refused or replaced with a warning.
- Unfinished files stay `.part` and are never passed off as completed MP4 recordings.
- Recording quality (profile and bitrate) is stored separately for **One camera**, **Two cameras** and **Screencast** modes; the screen stream has a resolution/FPS floor for bitrate to avoid blockiness while recording fast-moving content.
- **Screencast** extras: output resolution and FPS, a 0–10 second countdown before recording, and optional GIF export after stopping at 5–30 fps.

**🎙️ Sound**
- Optional audio from the selected microphone, gain 0–200 % and a live level display.
- PulseAudio, PipeWire through its Pulse compatibility layer, and ALSA — all through GStreamer. Older PulseAudio installations (for example on XFCE4) fall back to parsing the text `pactl list sources` output so microphone detection and the level monitor still work.

**🖥️ Preview**
- Preview is rendered through `gtk4paintablesink`; when that GStreamer sink is unavailable, the fallback `appsink` is used.
- Inline stream information in the top-right corner of the preview, toggled in Settings.
- Minimalist window mode (`F11` toggles, `Esc` leaves), with a window size from 5 to 100 % of the screen resolution; interface controls scale proportionally and the preview fills the window without black bars.
- Free window resizing with no limits tied to the camera resolution.
- Start and stop recording with the `Space` key.

**🎯 Focus and blur**
- V4L2 autofocus and manual absolute focus on cameras that expose these controls; unavailable controls are disabled with the reason shown.
- Optional background blur: the bundled MediaPipe Selfie Segmentation model (ONNX) runs through OpenCV DNN or ONNX Runtime. The saved preference survives while the components are missing.
- Focus and background blur are stored separately for each camera; the same camera can use different effects in different shooting modes.

**🩺 Diagnostics without a GUI**
- `--diagnostics`, `--list-devices`, `--verify-encoders`, `--self-test`, `--gui-selftest` and `--reset-config` work from the terminal and report missing components with package hints.

**📁 Per-camera settings**
- Stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (usually `~/.config/camera-recorder/config.json`), schema version 2, atomic writes, keyed by the camera's stable ID.

## Screenshots

<p align="center">
  <img src="docs/images/camera-recorder-main.png" width="440" alt="Camera Recorder main window">
  <img src="docs/images/camera-recorder-settings.png" width="300" alt="Camera Recorder settings window">
</p>

## Documentation

- [Install, update, remove](docs/install.md): RPM, DEB, Flatpak, AppImage, the one-line installer
- [Using Camera Recorder](docs/usage.md): running, profiles, codecs, audio, focus, blur, CLI checks, settings
- [Requirements, building, packaging](docs/building.md): supported platforms, source builds, tests, CI
- [Known limitations and troubleshooting](docs/troubleshooting.md)
- [CHANGELOG.md](CHANGELOG.md) — version history
- [Русская версия](README.ru.md) · Docs in Russian: [install](docs/ru/install.md) · [usage](docs/ru/usage.md) · [building](docs/ru/building.md) · [troubleshooting](docs/ru/troubleshooting.md)

## Contributing & thanks

Bugs and ideas: [issues](https://github.com/otetswoo/camera_recorder/issues). Rules, style and testing: [CONTRIBUTING.md](CONTRIBUTING.md). Vulnerability reports: [SECURITY.md](SECURITY.md) — privately, not in public issues.

Camera Recorder stands on GTK4, GStreamer and PyGObject. The bundled segmentation model is MediaPipe Selfie Segmentation (Apache-2.0). Third-party notices: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Author: Vladimir Kalyuzhin.

## License

[GPL-3.0-only](LICENSE). The bundled MediaPipe Selfie Segmentation model is [Apache-2.0](LICENSES/Apache-2.0.txt).
