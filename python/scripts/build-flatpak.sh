#!/bin/sh
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PROJECT=$(dirname "$ROOT")
APP=org.camera_recorder.CameraRecorder
BUILD="$PROJECT/build/flatpak-0.2.5"
REPO="$PROJECT/build/flatpak-repo"
VENDOR="$ROOT/.blur-deps"

# SDK org.gnome.Sdk//48 в этом окружении не загружается из-за медленного
# зеркала, поэтому сборка использует Platform 48 одновременно как SDK и
# runtime: приложение чисто Python-овое и не компилируется.
rm -rf "$BUILD"
flatpak build-init "$BUILD" "$APP" org.gnome.Platform//48 org.gnome.Platform//48
mkdir -p "$BUILD/files/source"
cp -a "$ROOT/camera_recorder" "$ROOT/models" "$ROOT/data" "$ROOT/docs" \
      "$ROOT/packaging" "$ROOT/README.md" "$ROOT/requirements.txt" \
      "$BUILD/files/source/"
cp -a "$PROJECT/pyproject.toml" "$PROJECT/LICENSE" "$PROJECT/THIRD_PARTY_NOTICES.md" \
      "$PROJECT/LICENSES" "$BUILD/files/source/"
flatpak build "$BUILD" sh -c 'set -e; install -d /app/share/camera-recorder /app/bin /app/share/applications /app/share/icons/hicolor/scalable/apps; cp -a /app/source/camera_recorder /app/source/models /app/source/data /app/source/docs /app/source/README.md /app/source/LICENSE /app/source/THIRD_PARTY_NOTICES.md /app/source/LICENSES /app/share/camera-recorder/; install -m755 /app/source/packaging/camera-recorder /app/bin/camera-recorder; install -m644 /app/source/data/camera-recorder.desktop /app/share/applications/org.camera_recorder.CameraRecorder.desktop; sed -i "s/^Icon=camera-recorder$/Icon=org.camera_recorder.CameraRecorder/" /app/share/applications/org.camera_recorder.CameraRecorder.desktop; install -m644 /app/source/data/camera-recorder.svg /app/share/icons/hicolor/scalable/apps/org.camera_recorder.CameraRecorder.svg; rm -rf /app/source'
if [ -d "$VENDOR" ]; then
    mkdir -p "$BUILD/files/share/camera-recorder/vendor"
    cp -a "$VENDOR/numpy" "$VENDOR/numpy.libs" "$VENDOR/cv2" "$VENDOR/onnxruntime" \
          "$VENDOR/opencv_python_headless.libs" \
          "$BUILD/files/share/camera-recorder/vendor/"
    for f in "$VENDOR"/numpy-*.dist-info/licenses/LICENSE.txt; do
        [ -f "$f" ] && install -m644 "$f" "$BUILD/files/share/camera-recorder/vendor/numpy/LICENSE.txt"
    done
fi
flatpak build-finish "$BUILD" --command=camera-recorder --share=ipc \
    --socket=wayland --socket=fallback-x11 --socket=session-bus \
    --device=dri --device=all --socket=pulseaudio --filesystem=xdg-videos \
    --talk-name=org.freedesktop.portal.Desktop \
    --env=PYTHONPATH=/app/share/camera-recorder:/app/share/camera-recorder/vendor \
    --env=CAMERA_RECORDER_MODELS=/app/share/camera-recorder/models
rm -rf "$REPO"; mkdir -p "$REPO"
flatpak build-export "$REPO" "$BUILD"
mkdir -p "$PROJECT/dist"
flatpak build-bundle "$REPO" "$PROJECT/dist/camera-recorder-0.2.5.flatpak" "$APP"
