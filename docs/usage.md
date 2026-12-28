[README](../README.md) · [Install](install.md) · [Usage](usage.md) · [Building](building.md) · [Troubleshooting](troubleshooting.md) · English · [Русский](ru/usage.md)

# Running, usage and settings

## Running the application

Start the installed application from the menu or with `camera-recorder`. To run directly from the source tree:

```sh
cd python
python3 -m camera_recorder
```

From the repository root, `PYTHONPATH=python python3 -m camera_recorder` is equivalent.

### Screenshots

Main window:

![Camera Recorder main window](images/camera-recorder-main.png)

Settings:

![Camera Recorder settings](images/camera-recorder-settings.png)

## Diagnostics and self-tests

Diagnostics and self-test commands:

```sh
python3 -m camera_recorder --version
python3 -m camera_recorder --diagnostics
python3 -m camera_recorder --list-devices
python3 -m camera_recorder --verify-encoders
python3 -m camera_recorder --self-test --test-source --seconds 3
python3 -m camera_recorder --self-test --test-source --with-audio --seconds 3
python3 -m camera_recorder --gui-selftest --seconds 3
python3 -m camera_recorder --reset-config
```

`--reset-config` explicitly overwrites the user configuration. The remaining listed commands are checks or self-tests; the `--self-test` commands write their test recordings to the selected output directory (`--output-dir`). `--debug` enables more detailed logging.

## Graphical interface

In the graphical interface, select a camera and optionally a microphone, then open Settings to choose the profile, resolution, frame rate, input format, video and audio parameters, focus and background blur. The record button starts and stops recording to the selected folder; the `Space` key does the same. `F11` toggles the minimalist window mode, and `Esc` returns to the normal mode. Changing the camera, profile or mode is blocked during recording.

### Shooting modes and tray

Use the mode switch in the main window header to choose **One camera**, **Two cameras**, **Screencast** or **Minimal mode**.

- **Two cameras:** select the main and front cameras in **Settings → Two cameras**; the swap button in the header exchanges them. The front camera mask supports rectangle, rounded rectangle and circle shapes, six positions and a size from 10 to 60 %. Focus and background blur are stored separately for each camera.
- **Screencast:** captures the screen through the PipeWire portal on Wayland or X11 capture. In **Settings → Screencast** configure the corner webcam (or disable it), its camera, resolution and FPS, the video resolution and FPS, profile and bitrate, GIF export and FPS (5–30), and the countdown from 0 to 10 seconds before recording.
- **Per-mode quality:** profile and bitrate are stored separately for **One camera**, **Two cameras** and **Screencast** modes.
- **System tray:** the StatusNotifierItem menu provides **Show window**, **Start/Stop recording** and **Quit**. Tray icons are supplied for light and dark themes and change while recording.
- **Minimal mode size:** the slider in **Settings → Interface** sets the window size from 5 to 100 % of the screen resolution; controls scale proportionally and the preview fills the window without black bars.

### Optional blur dependencies

If OpenCV or ONNX Runtime is not installed system-wide, place optional blur dependencies in `python/.blur-deps` (for example with `python3 -m pip install --target python/.blur-deps numpy opencv-python-headless onnxruntime`) or set `CAMERA_RECORDER_VENDOR` to a directory containing them. The application checks for the bundled model and reports the reason if blur cannot be enabled.

## Settings and configuration

The Settings window contains camera, recording, audio, focus, blur and application options:

- **Profiles:**
  - **Minimal** — smallest resolution supported by the camera, target 12 fps and low bitrate (220 kbps); automatic codec selection resolves to H.264.
  - **Standard** — target around 1280×720 at 25 fps and 1200 kbps; automatic codec selection resolves to H.264.
  - **High quality** — up to 1920×1080 at 30 fps and 4000 kbps; automatic codec selection prefers H.265/HEVC when a working encoder is available.
  - The actual resolution and frame rate are bounded by the camera's supported modes. Manual changes mark the selected profile as modified; choosing a built-in profile again restores its defaults.
- **Camera and mode:** camera selection, resolution (including validated custom width/height), frame rate and camera input format. Changing camera, profile or mode is blocked during recording.
- **Video:** video codec (`auto`, H.264, H.265/HEVC, VP9 or AV1), bitrate, container (MP4, MKV or WebM) and encoder preference.

### Supported output combinations

Supported combinations (when the corresponding GStreamer encoders, parsers and muxers are installed):

| Container | Video | Audio |
|---|---|---|
| MP4 | H.264, H.265/HEVC | AAC |
| MKV | H.264, H.265/HEVC, VP9, AV1 | AAC, Opus |
| WebM | VP9, AV1 | Opus |

MJPEG is supported as a camera input format, not as a final output codec. AV1, VP9 and Opus depend on installed GStreamer plugins and may be unavailable; incompatible combinations are rejected or replaced by a compatible choice with a warning.

- **Audio:** enable/disable recording, select a microphone, set gain up to 200 %, choose AAC or Opus and set the audio bitrate.
- **Focus:** autofocus and manual absolute focus for cameras that expose V4L2 focus controls.
- **Background blur:** enable/disable, strength, mask softness and quality mode. Availability depends on NumPy and OpenCV DNN or ONNX Runtime plus the bundled model; the saved preference is preserved if components are unavailable.
- **Stream information:** the **Show stream information** switch controls the existing inline block in the top-right corner of the main window. It applies immediately in preview and recording and is saved.
- **Output and information:** output folder, encoder preference, and the **About** section with the application version and project link.

### Configuration file

Settings are stored in `$XDG_CONFIG_HOME/camera-recorder/config.json` (normally `~/.config/camera-recorder/config.json`). The schema is version 2, writes are atomic through a temporary file, and per-camera profiles and focus values are keyed by the camera's stable ID. `--reset-config` is the explicit way to reset them.

---

[Back to README](../README.md)
