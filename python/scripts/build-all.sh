#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PROJECT=$(dirname "$ROOT")
VERSION=0.2.5
BUILD="$PROJECT/build/python-$VERSION"
DIST="$PROJECT/dist"
SRC="$BUILD/src/camera-recorder-$VERSION"

rm -rf "$BUILD"
mkdir -p "$SRC" "$BUILD/rpmbuild" "$BUILD/rpm-src" "$DIST"

find "$ROOT" -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} + 2>/dev/null || true
cp -a "$ROOT/camera_recorder" "$ROOT/models" "$ROOT/data" "$ROOT/packaging" \
      "$ROOT/docs" "$ROOT/README.md" "$ROOT/requirements.txt" "$SRC/"
cp -a "$PROJECT/pyproject.toml" "$PROJECT/LICENSE" "$PROJECT/THIRD_PARTY_NOTICES.md" \
      "$PROJECT/LICENSES" "$SRC/"
find "$SRC" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
chmod 755 "$SRC/packaging/camera-recorder"

echo "== RPM =="
tar -C "$BUILD/src" -czf "$BUILD/rpm-src/camera-recorder-$VERSION.tar.gz" \
    "camera-recorder-$VERSION"
rpmbuild -bb \
    --define "_topdir $BUILD/rpmbuild" \
    --define "_sourcedir $BUILD/rpm-src" \
    --define "_rpmdir $DIST" \
    --define "_buildrootdir $BUILD/rpmbuild/BUILDROOT" \
    "$ROOT/packaging/rpm/camera-recorder.spec"
find "$DIST" -maxdepth 2 -name "camera-recorder-${VERSION}*.rpm" -exec mv -f {} "$DIST/" \;

echo "== DEB =="
DEBROOT="$BUILD/deb-root"
rm -rf "$DEBROOT"
install -d "$DEBROOT/usr/share/camera-recorder" "$DEBROOT/usr/bin" \
           "$DEBROOT/usr/share/applications" \
           "$DEBROOT/usr/share/icons/hicolor/scalable/apps" \
           "$DEBROOT/DEBIAN"
cp -a "$ROOT/camera_recorder" "$ROOT/models" "$ROOT/data" "$ROOT/docs" \
      "$ROOT/README.md" "$DEBROOT/usr/share/camera-recorder/"
cp -a "$PROJECT/LICENSE" "$PROJECT/THIRD_PARTY_NOTICES.md" "$PROJECT/LICENSES" \
      "$DEBROOT/usr/share/camera-recorder/"
install -d "$DEBROOT/usr/share/camera-recorder/vendor"
if [ -d "$ROOT/.blur-deps" ]; then
    cp -a "$ROOT/.blur-deps/numpy" "$ROOT/.blur-deps/numpy.libs" \
          "$ROOT/.blur-deps/cv2" "$ROOT/.blur-deps/onnxruntime" \
          "$ROOT/.blur-deps/opencv_python_headless.libs" \
          "$DEBROOT/usr/share/camera-recorder/vendor/"
    for f in "$ROOT"/.blur-deps/numpy-*.dist-info/licenses/LICENSE.txt; do
        [ -f "$f" ] && install -m644 "$f" "$DEBROOT/usr/share/camera-recorder/vendor/numpy/LICENSE.txt"
    done
fi
install -m755 "$ROOT/packaging/camera-recorder" "$DEBROOT/usr/bin/camera-recorder"
install -m644 "$ROOT/data/camera-recorder.desktop" \
    "$DEBROOT/usr/share/applications/camera-recorder.desktop"
install -m644 "$ROOT/data/camera-recorder.svg" \
    "$DEBROOT/usr/share/icons/hicolor/scalable/apps/camera-recorder.svg"
cp "$ROOT/packaging/deb/control" "$DEBROOT/DEBIAN/control"
dpkg-deb --build --root-owner-group "$DEBROOT" "$DIST/camera-recorder_${VERSION}_amd64.deb"

echo "== AppImage =="
APPDIR="$BUILD/AppDir"
rm -rf "$APPDIR"
install -d "$APPDIR/usr/share/camera-recorder" "$APPDIR/usr/bin"
cp -a "$ROOT/camera_recorder" "$ROOT/models" "$ROOT/data" "$ROOT/docs" \
      "$ROOT/README.md" "$APPDIR/usr/share/camera-recorder/"
cp -a "$PROJECT/LICENSE" "$PROJECT/THIRD_PARTY_NOTICES.md" "$PROJECT/LICENSES" \
      "$APPDIR/usr/share/camera-recorder/"
install -d "$APPDIR/usr/share/camera-recorder/vendor"
if [ -d "$ROOT/.blur-deps" ]; then
    cp -a "$ROOT/.blur-deps/numpy" "$ROOT/.blur-deps/numpy.libs" \
          "$ROOT/.blur-deps/cv2" "$ROOT/.blur-deps/onnxruntime" \
          "$ROOT/.blur-deps/opencv_python_headless.libs" \
          "$APPDIR/usr/share/camera-recorder/vendor/"
    for f in "$ROOT"/.blur-deps/numpy-*.dist-info/licenses/LICENSE.txt; do
        [ -f "$f" ] && install -m644 "$f" "$APPDIR/usr/share/camera-recorder/vendor/numpy/LICENSE.txt"
    done
fi
install -m755 "$ROOT/packaging/camera-recorder" "$APPDIR/usr/bin/camera-recorder"
cp "$ROOT/packaging/camera-recorder" "$APPDIR/AppRun"
chmod 755 "$APPDIR/AppRun"
cp "$ROOT/data/camera-recorder.desktop" "$APPDIR/camera-recorder.desktop"
cp "$ROOT/data/camera-recorder.svg" "$APPDIR/camera-recorder.svg"
if command -v convert >/dev/null 2>&1; then
    convert -background none "$ROOT/data/camera-recorder.svg" -resize 256x256 "$APPDIR/camera-recorder.png"
    ln -sf camera-recorder.png "$APPDIR/.DirIcon"
else
    ln -sf camera-recorder.svg "$APPDIR/.DirIcon"
fi
TOOL="${APPIMAGETOOL:-$PROJECT/build/appimage-tools/appimagetool-x86_64.AppImage}"
if [ ! -x "$TOOL" ]; then
    TOOL=$(command -v appimagetool 2>/dev/null || true)
fi
if [ -z "$TOOL" ] || [ ! -x "$TOOL" ]; then
    echo "appimagetool не найден: задайте APPIMAGETOOL или установите appimagetool в PATH" >&2
    exit 1
fi
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$TOOL" --no-appstream "$APPDIR" \
    "$DIST/camera-recorder-${VERSION}-x86_64.AppImage"

echo "Готово. Артефакты:"
ls -l "$DIST"/camera-recorder*"$VERSION"*
