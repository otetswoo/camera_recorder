#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PROJECT=$(dirname "$ROOT")
VERSION=0.5.0
APP_ID=io.github.otetswoo.camerarecorder
LEGACY_APP_ID=org.camera_recorder.CameraRecorder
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
           "$DEBROOT/usr/share/icons/hicolor" \
           "$DEBROOT/usr/share/metainfo" \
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
install -m644 "$ROOT/data/$APP_ID.desktop" \
    "$DEBROOT/usr/share/applications/$APP_ID.desktop"
install -m644 "$ROOT/data/$APP_ID.metainfo.xml" \
    "$DEBROOT/usr/share/metainfo/$APP_ID.metainfo.xml"
cp -a "$ROOT/data/icons/hicolor/." "$DEBROOT/usr/share/icons/hicolor/"
install -d "$DEBROOT/usr/share/pixmaps"
ln -s "../icons/hicolor/256x256/apps/$APP_ID.png" "$DEBROOT/usr/share/pixmaps/$APP_ID.png"
cp "$ROOT/packaging/deb/control" "$DEBROOT/DEBIAN/control"
cat > "$DEBROOT/DEBIAN/postinst" <<EOF
#!/bin/sh
set -e
# Однократная миграция ресурсов прежнего Application ID.
rm -f /usr/share/applications/$LEGACY_APP_ID.desktop
rm -f /usr/share/icons/hicolor/scalable/apps/$LEGACY_APP_ID.svg
rm -f /usr/share/icons/hicolor/*/apps/$LEGACY_APP_ID.png
rm -f /usr/share/icons/hicolor/symbolic/apps/$LEGACY_APP_ID-symbolic.svg
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
exit 0
EOF
cat > "$DEBROOT/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$DEBROOT/DEBIAN/postinst" "$DEBROOT/DEBIAN/postrm"
dpkg-deb --build --root-owner-group "$DEBROOT" "$DIST/camera-recorder_${VERSION}_amd64.deb"

echo "== AppImage =="
APPDIR="$BUILD/AppDir"
rm -rf "$APPDIR"
install -d "$APPDIR/usr/share/camera-recorder" "$APPDIR/usr/bin" \
           "$APPDIR/usr/share/icons/hicolor" "$APPDIR/usr/share/applications" \
           "$APPDIR/usr/share/metainfo"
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
install -m644 "$ROOT/data/$APP_ID.desktop" "$APPDIR/usr/share/applications/$APP_ID.desktop"
install -m644 "$ROOT/data/$APP_ID.metainfo.xml" "$APPDIR/usr/share/metainfo/$APP_ID.metainfo.xml"
cp "$ROOT/data/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
cp "$ROOT/data/icons/hicolor/256x256/apps/$APP_ID.png" "$APPDIR/$APP_ID.png"
ln -sf "$APP_ID.png" "$APPDIR/.DirIcon"
cp -a "$ROOT/data/icons/hicolor/." "$APPDIR/usr/share/icons/hicolor/"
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
