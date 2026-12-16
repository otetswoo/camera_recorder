# Changelog

All notable user-visible changes to Camera Recorder are documented here. Versions follow
[Semantic Versioning](https://semver.org/). Git tags use the `v` prefix.

## [0.2.4] - 2026-12-14

### Added

- Minimalist window movement over free areas, with edges, the panel and interactive controls
  excluded.
- Automatic minimalist window sizing that fits the video aspect ratio while preserving
  proportions and restoring the normal window size on exit.
- Adaptive control states (`large`, `medium`, `compact`, `tiny`) with compact buttons, spacing
  and hidden secondary labels.
- Background blur softness setting, softer mask edges and native linear blending.
- Rounded window content.

### Improved

- Background blur metrics now report mask, blur, blend and frame timings.
- Camera switching and aspect-ratio changes update the minimalist window size.

## [0.2.3] - 2026-12-14

### Fixed

- The background blur switch now finds local blur dependencies, refreshes its state and shows
  a clear reason when blur is unavailable.
- Manual focus now uses absolute V4L2 units, keeps the selected value while a request is in
  progress, ignores stale responses and is disabled while autofocus is active.
- Floating buttons have a light background with dark, high-contrast text and readable states.
- Recordings follow the XDG Videos directory, including Flatpak and self-test runs.
