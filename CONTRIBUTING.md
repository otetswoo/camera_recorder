# Contributing to Camera Recorder

Thank you for considering a contribution. The project is developed for ALT Linux 11,
GNOME 48, Wayland, x86_64 and uses Python 3, GTK4/PyGObject, GStreamer, V4L2 and optional
OpenCV/ONNX Runtime.

## Development setup

Install the system dependencies listed in [README.md](README.md#installation-on-alt-linux),
then run the application and tests from the repository root:

```sh
python3 -m compileall -q python/camera_recorder python/tests
python3 -m pytest -q
CAMERA_RECORDER_HW=1 python3 -m pytest -q -m hardware
python3 -m camera_recorder --gui-selftest --seconds 3
```

For commands that launch the application module directly, run them from `python/` or set
`PYTHONPATH=python`. Optional blur dependencies can be installed into `python/.blur-deps` as
described in the README. Do not install packages into the system just to make tests pass.

## Guidelines

- Keep the Python code compatible with Python 3.10+ and follow the existing straightforward
  style: standard library first, small modules, clear names and no unnecessary abstractions.
- GTK widgets must only be updated in the GTK main thread. Blocking V4L2, GStreamer or encoder
  operations must not run in the main loop.
- Do not hard-code camera models, serial numbers, `/dev/videoN` paths or paths from a personal
  machine in application code, tests or documentation.
- Hardware tests must use real discovery and must skip when `CAMERA_RECORDER_HW=1` is not set.
  Never turn an unavailable camera, microphone or encoder into a synthetic pass.
- Add or update unit, GUI or integration tests for behaviour changes. Hardware-dependent
  behavior should also be recorded in the relevant report or changelog.
- Do not commit personal recordings, frames, configuration files, logs, caches, virtual
  environments, local dependencies, build outputs or IDE settings.
- Update `CHANGELOG.md` for user-visible changes. Do not change the project version or create a
  release tag without maintainer agreement.

## Licensing and third-party material

Camera Recorder is licensed under GNU GPL v3.0 only (`GPL-3.0-only`). By submitting a
contribution, you agree that it is provided under the same license, unless a file explicitly
states otherwise. Only contribute code or material you have the right to submit under these
terms.

Do not add code, binaries, models, fonts, icons or other assets with an incompatible or
unknown license. When adding a third-party component, record its name, version, license, source
and whether it is distributed, and update [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). A
permissive license of a Python package is not sufficient evidence for a bundled model or
binary; verify the model/binary license and preserve its notices.

## Pull requests

- Keep each pull request focused and describe what changed and why.
- State which tests were run and which checks were skipped or unavailable; include relevant
  hardware details only in anonymized form.
- Do not include secrets, tokens, personal data, private logs or machine-specific paths.
- Preserve existing user changes and unrelated files.
- Do not add automatic publishing, push or release workflows.
