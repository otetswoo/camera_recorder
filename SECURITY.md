# Security Policy

## Supported versions

| Version | Status |
|---|---|
| 0.3.0 | Current source version; security reports are accepted |
| 0.2.5 and earlier | Historical; fixes are not guaranteed |

## Reporting a vulnerability

Do not report security vulnerabilities in public GitHub issues, discussions or pull requests.

Use GitHub's private vulnerability reporting ("Report a vulnerability" in the
repository's Security tab at https://github.com/otetswoo/camera_recorder/security) if it is enabled. If private reporting is
unavailable, contact the repository owner through the contact method on their GitHub profile
and ask for a private channel; no project email address is published yet.

Please include:

- affected version and environment;
- a concise description of the issue and its impact;
- reproduction steps or a minimal proof of concept;
- whether personal data, recordings, camera/microphone access or local files can be affected;
- any suggested mitigation.

Do not attach real private recordings, keys, tokens, configuration files or personal data.
Use synthetic samples and redact local paths and device identifiers. Please allow time for
confirmation and a fix before public disclosure.

## Scope and notes

Camera Recorder runs locally and does not provide cloud services or network features. Relevant
security areas include unintended camera/microphone access, path handling, recording file
permissions, configuration parsing, GStreamer pipeline construction, unsafe use of device
metadata, dependency vulnerabilities and packaging scripts.

The Flatpak build uses broad device access (`--device=all`) because a separate V4L2 permission
is not available; this is documented in [README.md](README.md) and
[python/packaging/flatpak/README.md](python/packaging/flatpak/README.md). Diagnostics and logs
may contain local device names and paths, so review them before sharing.

Reports about unavailable hardware, audio/video synchronization, visual rendering or codec
quality without a security consequence are ordinary bugs; use the repository issue tracker
at https://github.com/otetswoo/camera_recorder/issues.
