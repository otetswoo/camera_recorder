from __future__ import annotations

from pathlib import Path

from camera_recorder.ui.tray import (
    TRAY_ICON_DIR,
    _SNI_XML,
    tray_icon_name,
    tray_icon_path,
    tray_theme_variant,
)


def test_tray_icons_exist_for_light_and_dark_themes():
    expected = {
        (False, "light"): "#2e3436",
        (False, "dark"): "#f6f5f4",
        (True, "light"): "#d70022",
        (True, "dark"): "#ff6b6b",
    }
    for (recording, variant), accent in expected.items():
        path = tray_icon_path(recording, variant)
        assert path is not None, (recording, variant)
        assert path.parent == TRAY_ICON_DIR
        assert path.name.startswith("camera-recorder-tray")
        text = path.read_text(encoding="utf-8")
        assert "<svg" in text and "viewBox=" in text
        assert accent in text
        assert text.count("<svg") == 1


def test_tray_theme_variant_maps_gnome_schemes_and_gtk_themes():
    assert tray_theme_variant("prefer-light", "adw-gtk3") == "light"
    assert tray_theme_variant("prefer-dark", "adw-gtk3") == "dark"
    assert tray_theme_variant("default", "") == "dark"
    assert tray_theme_variant("", "WhiteSur-dark") == "dark"
    assert tray_theme_variant("", "Adwaita-light") == "light"


def test_tray_icon_name_prefers_packaged_svg_files(tmp_path: Path):
    for recording in (False, True):
        for variant in ("light", "dark"):
            name = tray_icon_name(recording, variant)
            assert name.startswith("/")
            assert Path(name).is_file()
            assert Path(name).name.endswith(f"-{variant}.svg")
            if recording:
                assert "recording" in Path(name).name
            else:
                assert "recording" not in Path(name).name

    missing_dir = tmp_path / "missing"
    assert tray_icon_path(False, "light", missing_dir) is None
    assert tray_icon_name(False, "light", missing_dir) == "camera-web-symbolic"
    assert tray_icon_name(True, "dark", missing_dir) == "media-record-symbolic"


def test_sni_declares_icon_theme_path_for_themed_lookup():
    assert 'name="IconThemePath" type="s"' in _SNI_XML
    assert 'name="IconName" type="s"' in _SNI_XML
