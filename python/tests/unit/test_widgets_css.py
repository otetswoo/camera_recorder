from __future__ import annotations

import re

from camera_recorder.ui.widgets import CSS


def _rgb(value: str) -> tuple[int, int, int]:
    value = value.strip().lstrip("#")
    return tuple(int(value[index : index + 2], 16) for index in (0, 2, 4))


def _luminance(color: tuple[int, int, int]) -> float:
    channels = []
    for value in color:
        channel = value / 255.0
        channels.append(channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(foreground: str, background: str) -> float:
    a = _luminance(_rgb(foreground))
    b = _luminance(_rgb(background))
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def _rule(selector: str) -> str:
    for match in re.finditer(r"([^{}]+)\{([^}]*)\}", CSS, re.S):
        selectors = [item.strip() for item in match.group(1).split(",")]
        if selector in selectors:
            return match.group(2)
    raise AssertionError(f"нет правила {selector}")


def _color(rule: str, prop: str) -> str:
    match = re.search(
        rf"(?<![\w-]){prop}:\s*(?:alpha\()?(#[0-9a-fA-F]{{6}})", rule
    )
    assert match, f"нет {prop} в правиле: {rule}"
    return match.group(1)


def test_floating_button_contrast_in_normal_hover_and_active_states():
    for selector in (".bottom-bar .flat", ".floating-panel .flat"):
        normal = _rule(selector)
        assert _contrast(_color(normal, "color"), _color(normal, "background-color")) >= 4.5
    hover = _rule(".bottom-bar .flat:hover")
    assert _contrast(_color(hover, "color"), _color(hover, "background-color")) >= 4.5
    active = _rule(".bottom-bar .flat:active")
    assert _contrast(_color(active, "color"), _color(active, "background-color")) >= 4.5


def test_floating_panel_labels_are_light_on_dark():
    panel = _rule(".bottom-bar")
    background = _color(panel, "background-color")
    rule = _rule(".bottom-bar .timer-label")
    assert _contrast(_color(rule, "color"), background) >= 4.5


def test_record_button_contrast_and_disabled_state_present():
    normal = _rule(".record-button")
    assert _contrast(_color(normal, "color"), _color(normal, "background-color")) >= 4.5
    assert ":disabled" in CSS
    assert ":hover" in CSS
    assert ":active" in CSS


def test_record_button_overrides_theme_background_image():
    normal = _rule(".record-button")
    for prop in ("background-image", "border", "box-shadow"):
        assert re.search(rf"(?<![\w-]){prop}:\s*none", normal), prop
    for selector in (
        ".record-button:hover",
        ".record-button:active",
        ".record-button:disabled",
        ".record-button.recording",
        ".record-button.recording:hover",
    ):
        rule = _rule(selector)
        assert re.search(r"(?<![\w-])background-image:\s*none", rule), selector
        assert _color(rule, "background-color")
