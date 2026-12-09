"""Status badge rendering for the ModelGlot tray icon.

The tray menus of every supported platform render text only, so the badge in
the lower-right corner of the branded icon carries the exact status color. The
menu row repeats the state with a colored circle glyph that the platform color
emoji font paints.
"""

from enum import StrEnum
from functools import cache
from io import BytesIO

from PIL import Image, ImageDraw

from modelglot.cli.desktop_assets import app_icon_bytes

_ICON_SIZE = 64
_UPDATE_DOT_COLOR = "#22d3ee"
_BADGE_OUTLINE_COLOR = (6, 10, 21, 255)
_UPDATE_DOT_OUTLINE_COLOR = (6, 10, 21, 255)


class TrayIconState(StrEnum):
    """Visual states the tray icon can advertise."""

    RUNNING = "running"
    STARTING = "starting"
    STOPPING = "stopping"
    RESTARTING = "restarting"
    STOPPED = "stopped"
    UNKNOWN = "unknown"


_STATE_COLORS: dict[TrayIconState, str] = {
    TrayIconState.RUNNING: "#3ddc97",
    TrayIconState.STARTING: "#f5b455",
    TrayIconState.STOPPING: "#f5b455",
    TrayIconState.RESTARTING: "#f5b455",
    TrayIconState.STOPPED: "#f2708a",
    TrayIconState.UNKNOWN: "#8ea0c0",
}

_STATE_INDICATORS: dict[TrayIconState, str] = {
    TrayIconState.RUNNING: "\U0001f7e2",
    TrayIconState.STARTING: "\U0001f7e1",
    TrayIconState.STOPPING: "\U0001f7e1",
    TrayIconState.RESTARTING: "\U0001f7e1",
    TrayIconState.STOPPED: "\U0001f534",
    TrayIconState.UNKNOWN: "\u26aa",
}

TRANSIENT_STATES = frozenset(
    {
        TrayIconState.STARTING,
        TrayIconState.STOPPING,
        TrayIconState.RESTARTING,
    }
)


def state_color(state: TrayIconState) -> str:
    """Return the brand color used for one tray state."""

    return _STATE_COLORS[state]


def status_indicator(state: TrayIconState) -> str:
    """Return the colored circle shown in front of the status row.

    Native menus only render text, so the indicator is a color glyph that the
    operating system paints with the platform color emoji font.
    """

    return _STATE_INDICATORS[state]


def render_tray_icon(
    state: TrayIconState,
    *,
    pulse: bool = False,
    update_available: bool = False,
) -> Image.Image:
    """Render the branded tray icon with the status badge for one state."""

    image = _load_base_icon()
    draw = ImageDraw.Draw(image)
    _draw_badge(draw, state, ring=pulse and state in TRANSIENT_STATES)
    if update_available:
        _draw_update_dot(draw)
    return image


@cache
def _base_icon() -> Image.Image:
    with Image.open(BytesIO(app_icon_bytes(".png"))) as image:
        return image.convert("RGBA").resize(
            (_ICON_SIZE, _ICON_SIZE),
            Image.Resampling.LANCZOS,
        )


def _load_base_icon() -> Image.Image:
    return _base_icon().copy()


def _draw_badge(
    draw: ImageDraw.ImageDraw,
    state: TrayIconState,
    *,
    ring: bool,
) -> None:
    radius = round(_ICON_SIZE * 0.23)
    center = (_ICON_SIZE - radius - 1, _ICON_SIZE - radius - 1)
    draw.ellipse(
        (
            center[0] - radius,
            center[1] - radius,
            center[0] + radius,
            center[1] + radius,
        ),
        fill=_BADGE_OUTLINE_COLOR,
    )
    inner = radius - max(2, round(_ICON_SIZE * 0.045))
    box = (
        center[0] - inner,
        center[1] - inner,
        center[0] + inner,
        center[1] + inner,
    )
    color = state_color(state)
    if ring:
        draw.ellipse(box, outline=color, width=max(2, round(_ICON_SIZE * 0.05)))
    else:
        draw.ellipse(box, fill=color)


def _draw_update_dot(draw: ImageDraw.ImageDraw) -> None:
    radius = round(_ICON_SIZE * 0.12)
    center = (_ICON_SIZE - radius - 1, radius + 1)
    draw.ellipse(
        (
            center[0] - radius,
            center[1] - radius,
            center[0] + radius,
            center[1] + radius,
        ),
        fill=_UPDATE_DOT_OUTLINE_COLOR,
    )
    inner = max(1, radius - max(1, round(_ICON_SIZE * 0.03)))
    draw.ellipse(
        (
            center[0] - inner,
            center[1] - inner,
            center[0] + inner,
            center[1] + inner,
        ),
        fill=_UPDATE_DOT_COLOR,
    )
