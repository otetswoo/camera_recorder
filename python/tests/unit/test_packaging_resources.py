from __future__ import annotations

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from camera_recorder import APP_ID, APP_NAME, PROJECT_URL, __version__

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "python" / "data"
LEGACY_ID = "org.camera_recorder." + "CameraRecorder"
EXPECTED_ID = "io.github.otetswoo.camerarecorder"


def _desktop_fields(path: Path) -> dict[str, str]:
    return dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("[") and "=" in line
    )


def test_application_id_is_canonical():
    assert APP_ID == EXPECTED_ID
    assert APP_ID == APP_ID.lower()
    assert ".." not in APP_ID and APP_ID.count(".") >= 3
    assert APP_ID != LEGACY_ID


def test_desktop_file_matches_app_id():
    desktop = DATA / f"{APP_ID}.desktop"
    assert desktop.is_file()
    fields = _desktop_fields(desktop)
    assert fields["Type"] == "Application"
    assert fields["Name"] == APP_NAME
    assert fields["Exec"] == "camera-recorder"
    assert fields["Icon"] == APP_ID
    assert fields["Terminal"] == "false"
    assert "AudioVideo" in fields["Categories"] and "Recorder" in fields["Categories"]
    assert fields.get("StartupWMClass") == APP_ID
    assert fields.get("DBusActivatable") != "true"
    assert not fields["Icon"].startswith("/")
    assert fields.get("Comment")
    assert not (DATA / f"{LEGACY_ID}.desktop").exists()
    assert not (DATA / "camera-recorder.desktop").exists()
    if shutil.which("desktop-file-validate"):
        result = subprocess.run(
            ["desktop-file-validate", str(desktop)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_icon_assets_exist_for_required_locations():
    base = DATA / "icons" / "hicolor"
    svg = base / "scalable" / "apps" / f"{APP_ID}.svg"
    assert svg.is_file() and svg.stat().st_size > 100
    assert "<svg" in svg.read_text(encoding="utf-8")
    import struct

    for size in (16, 24, 32, 48, 64, 128, 256):
        png = base / f"{size}x{size}" / "apps" / f"{APP_ID}.png"
        assert png.is_file() and png.stat().st_size > 100
        data = png.read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", data[16:24]) == (size, size)
    assert "<svg" in svg.read_text(encoding="utf-8")
    symbolic = base / "symbolic" / "apps" / f"{APP_ID}-symbolic.svg"
    assert symbolic.is_file() and symbolic.stat().st_size > 50
    assert "currentColor" in symbolic.read_text(encoding="utf-8")
    for path in base.rglob("*"):
        assert LEGACY_ID not in path.name


def test_appstream_metainfo_is_valid_and_matches_id():
    path = DATA / f"{APP_ID}.metainfo.xml"
    assert path.is_file()
    root = ET.parse(path).getroot()
    assert root.tag == "component"
    assert root.attrib.get("type") == "desktop-application"
    assert root.findtext("id") == APP_ID
    assert root.findtext("name") == APP_NAME
    assert root.findtext("summary")
    assert root.findtext("project_license") == "GPL-3.0-only"
    assert root.findtext("metadata_license")
    launchable = root.find("launchable")
    assert launchable is not None
    assert launchable.attrib.get("type") == "desktop-id"
    assert launchable.text == f"{APP_ID}.desktop"
    developer = root.find("developer")
    assert developer is not None and developer.findtext("name")
    homepage = root.find("url[@type='homepage']")
    assert homepage is not None
    assert homepage.text == "https://github.com/otetswoo/camera_recorder"
    assert PROJECT_URL == homepage.text
    if shutil.which("appstreamcli"):
        result = subprocess.run(
            ["appstreamcli", "validate", "--explain", "--no-net", str(path)],
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "✘" not in result.stdout
        assert "W:" not in result.stdout


def test_packaging_uses_same_identifier():
    spec = ROOT / "python/packaging/rpm/camera-recorder.spec"
    flatpak = ROOT / "python/packaging/flatpak" / f"{APP_ID}.yaml"
    assert flatpak.is_file()
    for relative in (
        spec,
        flatpak,
        ROOT / "python/scripts/build-all.sh",
        ROOT / "python/scripts/build-flatpak.sh",
        ROOT / ".github/workflows/ci.yml",
    ):
        text = relative.read_text(encoding="utf-8")
        assert APP_ID in text, relative
    spec_text = spec.read_text(encoding="utf-8")
    assert f"%global appid {APP_ID}" in spec_text
    assert f"%{{appid}}.desktop" in spec_text
    assert f"%{{appid}}.metainfo.xml" in spec_text
    assert "%{appid}-symbolic.svg" in spec_text
    assert "%{_datadir}/metainfo" in spec_text
    assert "%{_datadir}/pixmaps/%{appid}.png" in spec_text
    assert "gtk4-update-icon-cache" in spec_text
    assert "--force --quiet --include-image-data" in spec_text
    assert "update-desktop-database" in spec_text
    assert "Release:        alt1" in spec_text
    assert " -q -f -t " not in spec_text
    assert "appstreamcli refresh" not in spec_text
    assert LEGACY_ID in spec_text  # только в %post-миграции
    yaml_text = flatpak.read_text(encoding="utf-8")
    assert f"app-id: {APP_ID}" in yaml_text
    assert f"data/{APP_ID}.desktop" in yaml_text
    assert f"data/{APP_ID}.metainfo.xml" in yaml_text
    assert "/app/share/metainfo" in yaml_text
    assert "data/icons/hicolor" in yaml_text
    build_all = (ROOT / "python/scripts/build-all.sh").read_text(encoding="utf-8")
    assert f"APP_ID={APP_ID}" in build_all
    assert "$APP_ID.desktop" in build_all
    assert "$APP_ID.metainfo.xml" in build_all
    assert "LEGACY_APP_ID=" + LEGACY_ID in build_all
    assert "/usr/share/metainfo" in build_all
    assert "$APPDIR/$APP_ID.desktop" in build_all
    assert "$APPDIR/$APP_ID.png" in build_all
    assert "usr/share/icons/hicolor" in build_all
    assert 'usr/share/pixmaps/$APP_ID.png' in build_all
    build_flatpak = (ROOT / "python/scripts/build-flatpak.sh").read_text(encoding="utf-8")
    assert f"APP={APP_ID}" in build_flatpak
    assert f"/app/share/applications/{APP_ID}.desktop" in build_flatpak
    assert f"/app/share/metainfo/{APP_ID}.metainfo.xml" in build_flatpak
    assert "/app/share/icons/hicolor" in build_flatpak
    assert __version__ == "0.5.0"


def test_legacy_id_absent_from_active_configuration():
    excluded_dirs = {
        ".git", "build", "build-logs", "dist", ".venv", ".test-deps",
        "__pycache__", ".pytest_cache", ".blur-deps", ".gigatool",
    }
    migration_files = {
        ROOT / "python/scripts/build-all.sh",
        ROOT / "python/packaging/rpm/camera-recorder.spec",
    }
    roots = ["README.md", "CHANGELOG.md", "THIRD_PARTY_NOTICES.md",
             "pyproject.toml", ".github", "python"]
    for entry in roots:
        path = ROOT / entry
        files = [path] if path.is_file() else sorted(path.rglob("*"))
        for file in files:
            if not file.is_file() or file in migration_files:
                continue
            if any(part in excluded_dirs for part in file.parts):
                continue
            if file.suffix in {".png", ".jpg", ".onnx", ".pyc"}:
                continue
            try:
                text = file.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            assert LEGACY_ID not in text, file
    for relative in (
        "python/camera_recorder/__init__.py",
        "python/camera_recorder/main.py",
        "python/camera_recorder/application.py",
        "python/camera_recorder/ui/selftest.py",
        "python/data/io.github.otetswoo.camerarecorder.desktop",
        "python/packaging/flatpak/io.github.otetswoo.camerarecorder.yaml",
    ):
        text = (ROOT / relative).read_text(encoding="utf-8")
        assert "org.camera_recorder" not in text, relative
    # Конфигурация не зависит от Application ID и остаётся в XDG-пути camera-recorder.
    paths_text = (ROOT / "python/camera_recorder/utils/paths.py").read_text(encoding="utf-8")
    assert 'APP_DIR = "camera-recorder"' in paths_text


def test_no_separate_stream_info_window():
    assert not (ROOT / "python/camera_recorder/ui/stream_info.py").exists()
    main_window = (ROOT / "python/camera_recorder/ui/main_window.py").read_text(encoding="utf-8")
    assert "StreamInfoWindow" not in main_window
    assert "stream_info import" not in main_window
    assert "transient_for" not in main_window
    assert "def _apply_stream_info_visibility" in main_window
    assert "def set_show_stream_info" in main_window
    assert "self.info_panel.set_halign(Gtk.Align.END)" in main_window
    assert "self.info_panel.set_valign(Gtk.Align.START)" in main_window
    assert "self.overlay.add_overlay(self.info_panel)" in main_window
    assert "set_size_request" not in main_window
    assert "fit_window_size" not in main_window
    assert "MIN_WINDOW_WIDTH" not in main_window


def test_built_packages_include_desktop_and_icons(tmp_path):
    import os
    import subprocess
    from shutil import which

    dist = ROOT / "dist"
    rpm = dist / f"camera-recorder-{__version__}-alt1.x86_64.rpm"
    deb = dist / f"camera-recorder_{__version__}_amd64.deb"
    appimage = dist / f"camera-recorder-{__version__}-x86_64.AppImage"
    flatpak = dist / f"camera-recorder-{__version__}.flatpak"
    sizes = (16, 24, 32, 48, 64, 128, 256)
    icon_suffixes = [f"icons/hicolor/{s}x{s}/apps/{APP_ID}.png" for s in sizes] + [
        f"icons/hicolor/scalable/apps/{APP_ID}.svg",
        f"icons/hicolor/symbolic/apps/{APP_ID}-symbolic.svg",
    ]
    desktop_suffix = f"applications/{APP_ID}.desktop"

    if rpm.is_file() and which("rpm"):
        listing = subprocess.run(
            ["rpm", "-qpl", str(rpm)], capture_output=True, text=True, check=True
        ).stdout
        for suffix in [*icon_suffixes, desktop_suffix, f"pixmaps/{APP_ID}.png"]:
            assert f"/usr/share/{suffix}" in listing, (rpm.name, suffix)
        scripts = subprocess.run(
            ["rpm", "-qp", "--qf", "%{POSTIN}", str(rpm)],
            capture_output=True, text=True, check=True,
        ).stdout
        assert "icon-theme.cache" in scripts
        assert "--include-image-data" in scripts
    else:
        pytest.skip("RPM-артефакт не собран")

    if deb.is_file() and which("dpkg-deb"):
        listing = subprocess.run(
            ["dpkg-deb", "-c", str(deb)], capture_output=True, text=True, check=True
        ).stdout
        for suffix in [*icon_suffixes, desktop_suffix, f"pixmaps/{APP_ID}.png"]:
            assert f"./usr/share/{suffix}" in listing, (deb.name, suffix)
    else:
        pytest.skip("DEB-артефакт не собран")

    if appimage.is_file():
        subprocess.run(
            [str(appimage), "--appimage-extract"],
            cwd=tmp_path,
            env={**os.environ, "APPIMAGE_EXTRACT_AND_RUN": "1", "HOME": str(tmp_path)},
            capture_output=True,
            text=True,
            check=True,
            timeout=180,
        )
        root = tmp_path / "squashfs-root"
        assert (root / f"{APP_ID}.desktop").is_file()
        assert (root / f"{APP_ID}.png").is_file()
        assert (root / ".DirIcon").exists()
        for suffix in icon_suffixes:
            assert (root / "usr/share" / suffix).is_file(), suffix
    else:
        pytest.skip("AppImage-артефакт не собран")

    if flatpak.is_file() and which("ostree") and which("flatpak"):
        repo = tmp_path / "flatpak-repo"
        repo.mkdir()
        subprocess.run(
            ["ostree", f"--repo={repo}", "init", "--mode=archive-z2"],
            capture_output=True, text=True, check=True,
        )
        subprocess.run(
            ["flatpak", "build-import-bundle", str(repo), str(flatpak)],
            capture_output=True, text=True, check=True, timeout=180,
        )
        ref = subprocess.run(
            ["ostree", f"--repo={repo}", "refs"],
            capture_output=True, text=True, check=True,
        ).stdout.strip().splitlines()[0]
        listing = subprocess.run(
            ["ostree", f"--repo={repo}", "ls", "-R", ref],
            capture_output=True, text=True, check=True,
        ).stdout
        for suffix in [*icon_suffixes, desktop_suffix]:
            assert suffix in listing, (flatpak.name, suffix)
    else:
        pytest.skip("Flatpak-артефакт не собран")

def test_launcher_integrates_appimage_when_run_directly(tmp_path):
    import os
    from shutil import which

    launcher = ROOT / "python" / "packaging" / "camera-recorder"
    appdir = tmp_path / "AppDir"
    share = appdir / "usr" / "share"
    (share / "camera-recorder").mkdir(parents=True)
    os.symlink(ROOT / "python" / "camera_recorder", share / "camera-recorder" / "camera_recorder")
    (share / "applications").mkdir(parents=True)
    shutil.copy(DATA / f"{APP_ID}.desktop", share / "applications" / f"{APP_ID}.desktop")
    shutil.copytree(DATA / "icons" / "hicolor", share / "icons" / "hicolor")
    appimage = tmp_path / "camera-recorder-0.5.0-x86_64.AppImage"
    appimage.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    appimage.chmod(0o755)
    home = tmp_path / "home"
    xdg = tmp_path / "xdg"
    stale_cache = xdg / "icons" / "hicolor" / "icon-theme.cache"
    stale_cache.parent.mkdir(parents=True)
    stale_cache.write_bytes(b"old-icon-cache-without-app")

    env = {
        **os.environ,
        "HOME": str(home),
        "XDG_DATA_HOME": str(xdg),
        "APPDIR": str(appdir),
        "APPIMAGE": str(appimage),
        "XDG_DATA_DIRS": "",
    }
    env.pop("XDG_DATA_DIRS")
    first = subprocess.run(
        [str(launcher), "--version"], capture_output=True, text=True, check=False, env=env, timeout=60
    )
    assert first.returncode == 0, first.stdout + first.stderr
    assert f"Camera Recorder {__version__}" in first.stdout
    desktop = xdg / "applications" / f"{APP_ID}.desktop"
    assert desktop.is_file()
    fields = _desktop_fields(desktop)
    assert fields["Exec"] == f'"{appimage}"'
    assert fields["Icon"] == APP_ID
    assert fields["StartupWMClass"] == APP_ID
    assert "TryExec" not in fields
    if which("desktop-file-validate"):
        result = subprocess.run(
            ["desktop-file-validate", str(desktop)], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stdout + result.stderr
    for icon in (DATA / "icons" / "hicolor").rglob("*"):
        if not icon.is_file():
            continue
        installed = xdg / "icons" / "hicolor" / icon.relative_to(DATA / "icons" / "hicolor")
        assert installed.is_file(), installed
        assert installed.read_bytes() == icon.read_bytes()
    assert stale_cache.is_file()
    assert APP_ID.encode() in stale_cache.read_bytes()

    desktop_mtime = desktop.stat().st_mtime_ns
    cache_mtime = stale_cache.stat().st_mtime_ns
    second = subprocess.run(
        [str(launcher), "--version"], capture_output=True, text=True, check=False, env=env, timeout=60
    )
    assert second.returncode == 0, second.stdout + second.stderr
    assert desktop.stat().st_mtime_ns == desktop_mtime
    assert stale_cache.stat().st_mtime_ns == cache_mtime

    plain_xdg = tmp_path / "xdg-plain"
    plain_env = {
        **env,
        "XDG_DATA_HOME": str(plain_xdg),
    }
    plain_env.pop("APPIMAGE")
    plain = subprocess.run(
        [str(launcher), "--version"], capture_output=True, text=True, check=False, env=plain_env, timeout=60
    )
    assert plain.returncode == 0, plain.stdout + plain.stderr
    assert not (plain_xdg / "applications" / f"{APP_ID}.desktop").exists()
