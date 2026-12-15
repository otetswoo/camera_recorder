# Changelog

All notable changes to Camera Recorder are documented here. Versions follow
[Semantic Versioning](https://semver.org/). Git tags use the `v` prefix, for example `v0.2.4`.

## [0.2.4] - 2026-12-14

### Added

- Minimalist window movement over free areas through `Gdk.Toplevel.begin_move`, with edges, the
  panel and interactive widgets excluded.
- Automatic minimalist window sizing that fits the video aspect ratio ("Fit" mode), with monitor
  limits and restoration of the normal window size.
- Adaptive control states `large/medium/compact/tiny` with smaller buttons and spacing and
  hidden secondary labels.
- Blur softness setting, mask narrowing and feathering, native `cv2.blendLinear` blending,
  detailed timing metrics and optional debug frames through `CAMERA_RECORDER_BLUR_DEBUG_DIR`.
- Rounded window content using GTK CSS (`content-clip`, `rounded-picture`).

### Changed

- Updated version metadata to 0.2.4 in the package, packaging files and documentation.
- Relicensed the project under GNU GPL v3.0 only (`GPL-3.0-only`).

### Known limitations

- Visual blur verification with a person in frame was not performed.
- Mouse dragging in GNOME Wayland, 4:3/aspect changes on real cameras, manual resizing in all
  adaptive ranges and compositor-dependent outer corners were not fully verified.
- Version 0.2.4 is not declared a final release.

## [0.2.3] - 2026-12-14

### Fixed

- Background blur switch now finds local dependencies in `python/.blur-deps` or `vendor`,
  refreshes its state and shows the reason when unavailable; blur worker errors are surfaced.
- Manual focus uses absolute V4L2 units (for example 20–800), keeps the pending value, ignores
  stale replies, disables the slider under autofocus and does not send `focus_absolute` while
  autofocus is enabled.
- Floating buttons use a light-gray background and high-contrast dark text; labels on the dark
  panel are readable.
- Recording directory follows XDG Videos, including Flatpak and self-test paths.

### Added

- Tests for blur availability/state, focus behaviour, widget contrast and XDG Videos.
- Packages include optional blur dependencies in DEB, AppImage and Flatpak; RPM declares
  system NumPy/OpenCV requirements.

### Known limitations

- Blur with a person in frame, USB camera reconnection, A/V synchronization by marker and a full
  manual GUI regression were not verified.

## [0.2.2] - 2026-12-14

### Fixed

- GStreamer EOS/bus race: recording finalization no longer loses the EOS message.
- Preview rendering was checked during recording on Wayland; recording with blur was checked,
  including a 60-second H.264 recording.
- Audio level indicator height is fixed at 120×10 px.
- Added a Flatpak build and package.

### Known limitations

- Several hardware scenarios and A/V synchronization remained unverified.

## [0.2.1] - 2026-12-14

### Changed

- V4L2 focus operations moved to a background `FocusWorker` with generation checks, a 4-second
  timeout and `GLib.idle_add` delivery; closing settings does not wait for a slow ioctl.
- Settings window uses only system GNOME decorations and no own close button.
- Sliders expand to available width (minimum 260 px).
- Rapid autofocus toggles converge to the last request.

### Removed

- Rust 0.1.4 sources, packaging and artifacts removed from the active project structure.

## [0.2.0] - 2026-12-14

### Added

- Python-only implementation using GTK4/PyGObject, GStreamer, V4L2, PulseAudio/PipeWire.
- Camera discovery, preview, H.264/HEVC MP4 recording, AAC audio with level meter, focus
  controls, profiles and minimalist mode.
- Optional background blur with the MediaPipe Selfie Segmentation ONNX model.
- RPM, DEB and AppImage packaging scripts.
