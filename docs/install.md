[README](../README.md) · [Install](install.md) · [Usage](usage.md) · [Building](building.md) · [Troubleshooting](troubleshooting.md) · English · [Русский](ru/install.md)

# Installation

## Requirements

Camera Recorder works on Linux with GTK4 and GStreamer. The verified configuration is ALT Workstation 11.2, GNOME 48, Wayland, x86_64. The full dependency list, verified platform table and package names for ALT Linux and Debian/Ubuntu are on the [Requirements and supported platforms](building.md#requirements-and-supported-platforms) page.

The current releases publish packages for `x86_64` only. The `install.sh` installer supports `x86_64` and `aarch64` provided that the release actually publishes a matching RPM.

## Latest release

Version **0.3.3** is published in [GitHub Releases](https://github.com/otetswoo/camera_recorder/releases/tag/v0.3.3). The release provides `x86_64` packages:

- [RPM package](https://github.com/otetswoo/camera_recorder/releases/download/v0.3.3/camera-recorder-0.3.3-alt1.x86_64.rpm)
- [DEB package](https://github.com/otetswoo/camera_recorder/releases/download/v0.3.3/camera-recorder_0.3.3_amd64.deb)
- [Flatpak bundle](https://github.com/otetswoo/camera_recorder/releases/download/v0.3.3/camera-recorder-0.3.3.flatpak)
- [AppImage](https://github.com/otetswoo/camera_recorder/releases/download/v0.3.3/camera-recorder-0.3.3-x86_64.AppImage)
- [SHA256SUMS](https://github.com/otetswoo/camera_recorder/releases/download/v0.3.3/SHA256SUMS)

No remote package repository is provided; packages can also be built from the source tree as described in [Building from source](building.md#building-from-source).

## Installing and updating from GitHub Releases (ALT Linux)

On ALT Linux, `install.sh` from the `main` branch downloads the RPM from the latest published GitHub Release, checks it and installs it with `apt-get`. The installer is a standalone script; it does not need EPM.

Install or update with one command:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash
```

Running the same command again updates an installed older version to the latest published release. If the installed version is already current, the script makes no changes; if the installed version is newer than the latest release, the script does not downgrade automatically and asks for explicit confirmation (or requires `--allow-downgrade` in non-interactive use).

To install the AppImage into the user's home directory without root, with an application menu entry and hicolor icons, use:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --appimage
```

Installer requirements: ALT Linux; architecture `x86_64` or `aarch64` with a matching RPM published in the release (the current release publishes an `x86_64` RPM only); utilities `curl`, `python3`, `sha256sum`, `mktemp`, `rpm` and `apt-get`. Installing requires administrator rights via `sudo` or a root session.

The script downloads the package to a temporary directory, verifies the HTTP status and file size, and checks the SHA-256 checksum when the release publishes one in a separate file or in the release description. If no checksum is available, it warns that the package integrity was not verified cryptographically; release v0.3.3 publishes `SHA256SUMS`. The package is installed with `apt-get install -y /path/to/package.rpm`; an explicitly allowed downgrade adds `-o APT::Get::allow-downgrade=true`.

Additional installer modes:

```sh
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --version
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --check
curl -fsSL https://raw.githubusercontent.com/otetswoo/camera_recorder/main/install.sh | bash -s -- --help
```

`--version` prints the latest available version, `--check` verifies the system, the selected package and its availability without installing, and `--help` shows usage.

## RPM package (ALT Linux)

To install an RPM manually, open the [latest release page](https://github.com/otetswoo/camera_recorder/releases/latest), download the `.rpm` file for your architecture and install it with administrator rights:

```sh
sudo apt-get install ./camera-recorder-<version>-alt<release>.<arch>.rpm
```

Install the system dependencies listed on the [Requirements and supported platforms](building.md#requirements-and-supported-platforms) page as administrator. For background blur, also install `python3-module-numpy` and `python3-module-opencv`. The 0.3.3 RPM declares these dependencies, includes the full hicolor icon set (PNG 16/24/32/48/64/128/256 and scalable SVG) and updates the icon cache and desktop database on installation and removal.

## DEB package (Debian/Ubuntu)

On Debian/Ubuntu, install the Python, GTK4 and GStreamer dependencies listed on the [Requirements and supported platforms](building.md#requirements-and-supported-platforms) page; install `gstreamer1.0-gtk4` for the faster preview path and `python3-numpy`/`python3-opencv` if you want background blur. Install the downloaded or locally built `.deb` with `apt` or `dpkg` using administrator rights. The `.deb` package targets these base/GStreamer dependencies and does not require a GNOME or KDE desktop package; it has not been verified on a Debian/Ubuntu system in our test environment.

## Flatpak

To install the Flatpak bundle from the release or a local build for the current user:

```sh
flatpak install --user dist/camera-recorder-0.3.3.flatpak
```

Flatpak build details and sandbox permissions are described in [Building Flatpak](building.md#building-flatpak).

## AppImage

An AppImage can be made executable and started directly:

```sh
chmod +x camera-recorder-0.3.3-x86_64.AppImage
./camera-recorder-0.3.3-x86_64.AppImage
```

The AppImage is **not fully self-contained**: it uses the system Python, PyGObject/GIR typelibs, GTK4 and GStreamer stack. The required system dependencies must be installed on the target machine; on a minimal system without GTK4, use the RPM, DEB or Flatpak instead.

---

[Back to README](../README.md)
