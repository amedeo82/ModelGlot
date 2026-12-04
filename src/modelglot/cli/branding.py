"""Shared ModelGlot terminal branding.

The wordmark is the canonical MODELGLOT ASCII rendering used by every
ModelGlot terminal surface. Installer scripts embed the same lines because
they run standalone; `tests/cli/test_branding.py` keeps both copies in sync.
"""

import os
import sys
from collections.abc import Sequence
from typing import Protocol, TextIO, cast

WORDMARK: tuple[str, ...] = (
    "█   █  ███  ████  █████ █      ████ █      ███  █████",
    "██ ██ █   █ █   █ █     █     █     █     █   █   █  ",
    "█ █ █ █   █ █   █ ████  █     █ ███ █     █   █   █  ",
    "█   █ █   █ █   █ █     █     █   █ █     █   █   █  ",
    "█   █  ███  ████  █████ █████  ███  █████  ███    █  ",
)

SUBTITLE = "Open-source local control plane for coding agents and AI clients."

TAGLINE = (
    "Four API protocols · 61 providers · resilient routing · "
    "browser sessions · messaging"
)

METADATA: tuple[str, ...] = ("AGPL-3.0", "Python 3.14", "12 harnesses", "61 providers")

URL = "https://github.com/amedeo82/ModelGlot"

GRADIENT: tuple[tuple[int, int, int], ...] = (
    (34, 211, 238),
    (56, 182, 242),
    (106, 157, 245),
    (139, 92, 246),
    (124, 77, 237),
)

RESET = "\033[0m"

OK_MARKER = "✓"
WARN_MARKER = "!"
FAIL_MARKER = "✗"
INFO_MARKER = "▸"
DONE_MARKER = "✔"

WHITE_RGB = (248, 250, 252)
OK_RGB = (61, 220, 151)
WARN_RGB = (245, 180, 85)
FAIL_RGB = (242, 112, 138)
ACCENT_RGB = (34, 211, 238)
VIOLET_RGB = (139, 92, 246)
DIM_RGB = (140, 160, 192)

RULE_WIDTH = 54

_ASCII_REPLACEMENTS = {
    "⦿": "*",
    "✓": "+",
    "✗": "x",
    "▸": ">",
    "✔": "*",
    "→": "->",
    "·": "-",
    "─": "-",
    "—": "-",
}

_ACCENT_RGB = ACCENT_RGB
_VIOLET_RGB = VIOLET_RGB
_DIM_RGB = DIM_RGB


def _encode_safe(text: str, stream: TextIO) -> str:
    """Replace glyphs the target stream cannot encode with ASCII equivalents."""

    encoding = getattr(stream, "encoding", None)
    if not encoding:
        return text
    try:
        text.encode(encoding)
    except LookupError, UnicodeEncodeError:
        return "".join(_ASCII_REPLACEMENTS.get(character, "?") for character in text)
    return text


class _WindowsFunction(Protocol):
    argtypes: tuple[object, ...]
    restype: type[object]

    def __call__(self, *arguments: object) -> int: ...


def _enable_windows_virtual_terminal() -> bool:
    """Turn on ANSI processing for the Windows console when it is available."""

    if sys.platform != "win32":
        return False
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        get_std_handle = cast(_WindowsFunction, kernel32.GetStdHandle)
        get_std_handle.argtypes = (ctypes.c_int32,)
        get_std_handle.restype = ctypes.c_void_p
        get_console_mode = cast(_WindowsFunction, kernel32.GetConsoleMode)
        get_console_mode.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32))
        get_console_mode.restype = ctypes.c_int32
        set_console_mode = cast(_WindowsFunction, kernel32.SetConsoleMode)
        set_console_mode.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        set_console_mode.restype = ctypes.c_int32

        handle = get_std_handle(-11)
        if not handle:
            return False
        mode = ctypes.c_uint32()
        if not get_console_mode(handle, ctypes.byref(mode)):
            return False
        enable_virtual_terminal = 0x0004
        if mode.value & enable_virtual_terminal:
            return True
        return bool(set_console_mode(handle, mode.value | enable_virtual_terminal))
    except AttributeError, OSError, ValueError:
        return False


def supports_color(stream: TextIO | None = None) -> bool:
    """Report whether ANSI colors can be used on the given stream."""

    target = stream if stream is not None else sys.stdout
    if os.environ.get("NO_COLOR") is not None:
        return False
    if os.environ.get("TERM", "").lower() == "dumb":
        return False
    isatty = getattr(target, "isatty", None)
    if isatty is None or not isatty():
        return False
    if sys.platform == "win32":
        return _enable_windows_virtual_terminal()
    return True


def paint(text: str, rgb: tuple[int, int, int], enabled: bool) -> str:
    """Wrap text in a truecolor escape sequence when colors are enabled."""

    if not enabled:
        return text
    red, green, blue = rgb
    return f"\033[38;2;{red};{green};{blue}m{text}{RESET}"


def wordmark_lines(enabled: bool) -> list[str]:
    """Return the MODELGLOT wordmark, one gradient stop per row."""

    if not enabled:
        return list(WORDMARK)
    return [paint(line, GRADIENT[index], True) for index, line in enumerate(WORDMARK)]


def rule(width: int = RULE_WIDTH) -> str:
    """Return the horizontal rule used between branded sections."""

    return "─" * width


def metadata_line(values: Sequence[str], *, enabled: bool = False) -> str:
    """Return the metadata row, for example "AGPL-3.0 · Python 3.14"."""

    pieces = [paint("──", DIM_RGB, enabled)]
    for index, value in enumerate(values):
        if index:
            pieces.append(paint(" · ", DIM_RGB, enabled))
        pieces.append(paint(value, ACCENT_RGB, enabled))
    return "".join(pieces)


def _metadata_line_for(values: Sequence[str], stream: TextIO, *, enabled: bool) -> str:
    """Return the metadata row with glyphs the stream can encode."""

    safe_values = [_encode_safe(value, stream) for value in values]
    return metadata_line(safe_values, enabled=enabled)


def banner_lines(
    enabled: bool,
    *,
    tagline: bool = False,
    metadata: Sequence[str] = (),
    url: str = "",
) -> list[str]:
    """Return the full branded banner block."""

    lines = wordmark_lines(enabled)
    lines.append("")
    lines.append(paint(SUBTITLE, WHITE_RGB, enabled))
    if tagline:
        lines.append(paint(TAGLINE, DIM_RGB, enabled))
    if metadata:
        lines.append("")
        lines.append(metadata_line(metadata, enabled=enabled))
    if url:
        lines.append(paint(url, DIM_RGB, enabled))
    return lines


def print_banner(
    stream: TextIO | None = None,
    *,
    tagline: bool = False,
    metadata: Sequence[str] = (),
    url: str = "",
    enabled: bool | None = None,
) -> None:
    """Print the MODELGLOT banner with the project subtitle."""

    target = stream if stream is not None else sys.stdout
    colored = supports_color(target) if enabled is None else enabled
    for line in banner_lines(colored, tagline=tagline, metadata=metadata, url=url):
        print(line, file=target)


def print_rule(
    *,
    stream: TextIO | None = None,
    width: int = RULE_WIDTH,
    enabled: bool | None = None,
) -> None:
    """Print the dim horizontal rule used between branded sections."""

    target = stream if stream is not None else sys.stderr
    colored = supports_color(target) if enabled is None else enabled
    print(paint(_encode_safe(rule(width), target), DIM_RGB, colored), file=target)


def print_header(
    title: str,
    *,
    detail: str = "",
    tone: str = "accent",
    stream: TextIO | None = None,
    enabled: bool | None = None,
) -> None:
    """Print a compact branded header for command line surfaces."""

    target = stream if stream is not None else sys.stderr
    colored = supports_color(target) if enabled is None else enabled
    marker = paint(_encode_safe("⦿", target), ACCENT_RGB, colored)
    if tone == "fail":
        heading_rgb = FAIL_RGB
    elif tone == "violet":
        heading_rgb = VIOLET_RGB
    else:
        heading_rgb = ACCENT_RGB
    heading = paint(title.upper(), heading_rgb, colored)
    line = f"{marker} {heading}"
    if detail:
        line = f"{line} {paint(_encode_safe(detail, target), DIM_RGB, colored)}"
    print(line, file=target)


def print_launch_header(
    target: str,
    *,
    stream: TextIO | None = None,
    enabled: bool | None = None,
) -> None:
    """Print the compact launcher header, for example "MODELGLOT -> Claude Code"."""

    target_stream = stream if stream is not None else sys.stderr
    colored = supports_color(target_stream) if enabled is None else enabled
    marker = paint(_encode_safe("⦿", target_stream), ACCENT_RGB, colored)
    heading = paint("MODELGLOT", VIOLET_RGB, colored)
    arrow = paint(_encode_safe("→", target_stream), DIM_RGB, colored)
    label = paint(_encode_safe(target, target_stream), ACCENT_RGB, colored)
    print(f"{marker} {heading} {arrow} {label}", file=target_stream)


def print_note(
    text: str,
    *,
    stream: TextIO | None = None,
    enabled: bool | None = None,
) -> None:
    """Print a dim explanatory line."""

    target = stream if stream is not None else sys.stderr
    colored = supports_color(target) if enabled is None else enabled
    print(paint(_encode_safe(text, target), DIM_RGB, colored), file=target)


def status_line(
    label: str,
    detail: str = "",
    *,
    status: str = "ok",
    label_width: int = 0,
    stream: TextIO | None = None,
    enabled: bool | None = None,
) -> None:
    """Print one branded status line."""

    target = stream if stream is not None else sys.stdout
    colored = supports_color(target) if enabled is None else enabled
    if status == "ok":
        marker, rgb = OK_MARKER, OK_RGB
    elif status == "warn":
        marker, rgb = WARN_MARKER, WARN_RGB
    elif status == "fail":
        marker, rgb = FAIL_MARKER, FAIL_RGB
    else:
        marker, rgb = "·", DIM_RGB
    marker = _encode_safe(marker, target)
    padded = (
        _encode_safe(label, target).ljust(label_width)
        if label_width
        else _encode_safe(label, target)
    )
    line = f"{paint(marker, rgb, colored)} {paint(padded, WHITE_RGB, colored)}"
    if detail:
        line = f"{line} {paint(_encode_safe(detail, target), DIM_RGB, colored)}"
    print(line, file=target)
