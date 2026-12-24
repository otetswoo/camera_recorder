[README](../README.md) · [Install](install.md) · [Usage](usage.md) · [Building](building.md) · [Troubleshooting](troubleshooting.md) · English · [Русский](ru/troubleshooting.md)

# Known limitations and troubleshooting

## Known limitations

- The published GitHub releases contain `x86_64` packages only; other architectures and distributions are not covered by those assets. The `install.sh` installer cannot install on an architecture for which the release has no RPM.
- The current release has no published checksum file; the installer warns that package integrity was not verified cryptographically.
- Native Xorg (without XWayland), KDE Plasma, XFCE4 and ALT Education 11.2 are not verified in the available test environment. Their compatibility is addressed in the source and package metadata, but they remain untested until tested on target machines.
- Visual background-blur verification with a person in frame has not been performed.
- Actual mouse dragging of the minimalist window in GNOME Wayland is not automated; unit tests cover the `Gdk.Toplevel.begin_move` predicate and call path. Manual resizing across all adaptive ranges and the `tiny` state were not tested with a mouse; outer window corners depend on the compositor.
- 4:3 and aspect-ratio changes on real cameras were verified only by unit tests in the preparation environment; the available camera stream is 16:9.
- Generic camera compatibility, long recordings, USB reconnection, microphone hot-unplug and A/V synchronization require validation on target hardware.
- The RPM package uses system NumPy and OpenCV for background blur and declares them as dependencies; if they are unavailable in the distribution repositories, installing the package may require installing those dependencies. DEB/AppImage/Flatpak include optional vendor dependencies only when they are present during the build.
- The AppImage relies on system GTK4/GStreamer/PyGObject typelibs and is not a fully self-contained bundle. Flatpak camera access uses broad `--device=all` because a V4L2 portal path is not available to GStreamer `v4l2src`.
- A complete legal review of dependency licenses has not been performed; [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) is based on package metadata and upstream sources.

## Troubleshooting

- **The GUI does not start or reports a missing dependency.** Run `python3 -m camera_recorder --diagnostics`: it works without a GUI and reports missing components with package hints. The GUI requires PyGObject, the GTK4 runtime **and** the `Gtk-4.0`/`Gdk-4.0` typelibs, and GStreamer with the `Gst-1.0`/`GstApp-1.0` typelibs. On ALT Linux this normally means `python3-module-pygobject3`, `libgtk4`, `libgtk4-gir`, `libgstreamer1.0-gir`, `libgst-plugins1.0-gir` and the GStreamer plugin sets listed in [Requirements and supported platforms](building.md#requirements-and-supported-platforms).
- **The camera is not found or is unavailable.** Check `python3 -m camera_recorder --list-devices`, the presence of `/dev/video*` and membership in the `video` group. In Flatpak the camera is accessible only through the broad `--device=all` permission, because GStreamer `v4l2src` does not use Camera Portal.
- **There is no preview or the slow fallback path is used.** Install `gst-plugin-gtk4` (ALT Linux) or `gstreamer1.0-gtk4` (Debian/Ubuntu) for `gtk4paintablesink`. Without it, the application uses `appsink` and continues to work.
- **A video or audio codec cannot be selected.** Run `python3 -m camera_recorder --diagnostics` and `--verify-encoders`: they show the installed encoders, parsers and muxers. AV1, VP9 and Opus depend on GStreamer plugins and may be unavailable; incompatible combinations are not accepted.
- **Background blur is unavailable.** Install NumPy and OpenCV (`python3-module-numpy`, `python3-module-opencv` on ALT Linux) or ONNX Runtime, or point `CAMERA_RECORDER_VENDOR` / `python/.blur-deps` to local dependencies. The application reports the reason; other functions continue to work. The saved blur preference is not reset.
- **The recording did not finish or the file is missing.** Check write permissions and free space in the output folder and run the application with `--debug` for detailed logs. Unfinished files have the `.part` extension and are not presented as successfully recorded MP4 files.
- **Settings need to be reset.** Run `python3 -m camera_recorder --reset-config`; the command explicitly overwrites the configuration file with defaults.
- **The AppImage does not start on a minimal system.** The AppImage does not bundle GTK4, GStreamer or PyGObject; install the system dependencies listed in [Requirements and supported platforms](building.md#requirements-and-supported-platforms) or use RPM, DEB or Flatpak.

---

[Back to README](../README.md)
