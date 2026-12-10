"""Colored status badges rendered into the ModelGlot tray icon."""

from PIL import Image

from modelglot.cli.desktop_tray_icon import (
    TrayIconState,
    render_tray_icon,
    state_color,
    status_indicator,
)

_RUNNING_COLOR = (61, 220, 151)
_AMBER_COLOR = (245, 180, 85)
_STOPPED_COLOR = (242, 112, 138)
_UNKNOWN_COLOR = (142, 160, 192)
_UPDATE_COLOR = (34, 211, 238)


def _badge_center(image: Image.Image) -> tuple[int, int]:
    size = image.width
    radius = round(size * 0.23)
    return size - radius - 1, size - radius - 1


def _pixel(image: Image.Image, point: tuple[int, int]) -> tuple[int, int, int]:
    value = image.getpixel(point)
    assert isinstance(value, tuple)
    red, green, blue = value[0], value[1], value[2]
    return red, green, blue


def test_every_state_uses_its_brand_color() -> None:
    assert state_color(TrayIconState.RUNNING) == "#3ddc97"
    assert state_color(TrayIconState.STARTING) == "#f5b455"
    assert state_color(TrayIconState.STOPPING) == "#f5b455"
    assert state_color(TrayIconState.RESTARTING) == "#f5b455"
    assert state_color(TrayIconState.STOPPED) == "#f2708a"
    assert state_color(TrayIconState.UNKNOWN) == "#8ea0c0"


def test_every_state_uses_a_colored_menu_indicator() -> None:
    assert status_indicator(TrayIconState.RUNNING) == "🟢"
    assert status_indicator(TrayIconState.STARTING) == "🟡"
    assert status_indicator(TrayIconState.STOPPING) == "🟡"
    assert status_indicator(TrayIconState.RESTARTING) == "🟡"
    assert status_indicator(TrayIconState.STOPPED) == "🔴"
    assert status_indicator(TrayIconState.UNKNOWN) == "⚪"


def test_running_state_renders_a_green_badge() -> None:
    image = render_tray_icon(TrayIconState.RUNNING)

    assert _pixel(image, _badge_center(image)) == _RUNNING_COLOR


def test_transient_state_renders_an_amber_badge() -> None:
    image = render_tray_icon(TrayIconState.STARTING)

    assert _pixel(image, _badge_center(image)) == _AMBER_COLOR


def test_stopped_state_renders_a_red_badge() -> None:
    image = render_tray_icon(TrayIconState.STOPPED)

    assert _pixel(image, _badge_center(image)) == _STOPPED_COLOR


def test_unknown_state_renders_a_gray_badge() -> None:
    image = render_tray_icon(TrayIconState.UNKNOWN)

    assert _pixel(image, _badge_center(image)) == _UNKNOWN_COLOR


def test_pulsing_badge_leaves_the_center_empty() -> None:
    filled = render_tray_icon(TrayIconState.STARTING)
    pulsed = render_tray_icon(TrayIconState.STARTING, pulse=True)

    assert _pixel(pulsed, _badge_center(pulsed)) != _AMBER_COLOR
    assert _pixel(filled, _badge_center(filled)) == _AMBER_COLOR


def test_pulse_does_not_change_stable_states() -> None:
    stable = render_tray_icon(TrayIconState.RUNNING)
    pulsed = render_tray_icon(TrayIconState.RUNNING, pulse=True)

    assert _pixel(pulsed, _badge_center(pulsed)) == _RUNNING_COLOR
    assert _pixel(stable, _badge_center(stable)) == _RUNNING_COLOR


def test_available_update_adds_a_cyan_dot() -> None:
    image = render_tray_icon(TrayIconState.RUNNING, update_available=True)
    size = image.width
    radius = round(size * 0.12)
    dot_center = (size - radius - 1, radius + 1)

    assert _pixel(image, dot_center) == _UPDATE_COLOR


def test_rendered_icon_keeps_the_branded_artwork() -> None:
    image = render_tray_icon(TrayIconState.RUNNING)

    assert image.mode == "RGBA"
    assert image.size == (64, 64)
