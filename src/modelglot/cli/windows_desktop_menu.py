"""Native icons for the ModelGlot Windows tray menu.

Windows renders menu item bitmaps with alpha blending when the bitmap is a
32-bit ``BI_RGB`` DIB section that stores pre-multiplied alpha. That lets the
tray menu show a colored status LED and branded glyphs even though the native
menu text renderer cannot color a single entry.
"""

import ctypes
import os
import sys
from collections.abc import Sequence
from ctypes import wintypes
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Protocol, cast

from PIL import Image, ImageDraw, ImageFont

_MENU_FONT_FILE = "seguisym.ttf"
_BASE_ICON_SIZE = 16
_SUPERSAMPLE = 4
_DIB_RGB_COLORS = 0
_MF_BYPOSITION = 0x00000400
_MIIM_BITMAP = 0x00000080
_BASE_DPI = 96


@dataclass(frozen=True)
class MenuIcon:
    """One icon rendered next to a tray menu entry."""

    glyph: str = ""
    color: str = "#ffffff"
    filled: bool = False


@dataclass(frozen=True)
class MenuIconSpec:
    """One icon attached to a native menu entry, matched on its label."""

    prefix: str
    icon: MenuIcon


class _MenuCountFunction(Protocol):
    def __call__(self, menu: int) -> int: ...


class _MenuStringFunction(Protocol):
    def __call__(
        self,
        menu: int,
        item: int,
        buffer: object,
        size: int,
        flags: int,
    ) -> int: ...


class _SetMenuItemInfoFunction(Protocol):
    def __call__(
        self,
        menu: int,
        item: int,
        by_position: bool,
        info: object,
    ) -> bool: ...


class _CreateDibSectionFunction(Protocol):
    def __call__(
        self,
        device_context: object,
        info: object,
        usage: int,
        bits: object,
        section: object,
        offset: int,
    ) -> int: ...


class _DpiFunction(Protocol):
    def __call__(self, window: int) -> int: ...


class _BitmapInfo(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
        ("bmiColors", wintypes.DWORD * 3),
    ]


class _MenuItemInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("fMask", wintypes.UINT),
        ("fType", wintypes.UINT),
        ("fState", wintypes.UINT),
        ("wID", wintypes.UINT),
        ("hSubMenu", wintypes.HMENU),
        ("hbmpChecked", wintypes.HBITMAP),
        ("hbmpUnchecked", wintypes.HBITMAP),
        ("dwItemData", ctypes.c_size_t),
        ("dwTypeData", ctypes.c_wchar_p),
        ("cch", wintypes.UINT),
        ("hbmpItem", wintypes.HBITMAP),
    ]


def supports_menu_icons() -> bool:
    """Return whether the platform can render alpha blended menu icons."""

    return sys.platform == "win32" and _menu_font_path() is not None


def menu_icon_size(window: int = 0) -> int:
    """Return the icon size in pixels for the current display scale."""

    dpi = _window_dpi(window)
    return max(_BASE_ICON_SIZE, round(_BASE_ICON_SIZE * dpi / _BASE_DPI))


def render_menu_icon(icon: MenuIcon, size: int) -> Image.Image:
    """Render one menu icon into an RGBA image."""

    scale = max(1, size) * _SUPERSAMPLE
    image = Image.new("RGBA", (scale, scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if icon.filled:
        inset = round(scale * 0.24)
        draw.ellipse(
            (inset, inset, scale - inset - 1, scale - inset - 1),
            fill=_rgba(icon.color),
        )
    else:
        _draw_glyph(draw, icon, scale)
    return image.resize((max(1, size), max(1, size)), Image.Resampling.LANCZOS)


def create_menu_bitmap(icon: MenuIcon, size: int) -> int | None:
    """Render one menu icon into a 32-bit alpha blended DIB section."""

    if sys.platform != "win32":
        return None
    image = render_menu_icon(icon, size)
    pixels = _premultiplied_bgra(image)
    info = _BitmapInfo()
    info.biSize = ctypes.sizeof(_BitmapInfo)
    info.biWidth = size
    info.biHeight = -size
    info.biPlanes = 1
    info.biBitCount = 32
    info.biCompression = 0
    bits = ctypes.c_void_p()
    create_dib_section = cast(
        _CreateDibSectionFunction,
        _gdi32().CreateDIBSection,
    )
    bitmap = create_dib_section(
        None,
        ctypes.byref(info),
        _DIB_RGB_COLORS,
        ctypes.byref(bits),
        None,
        0,
    )
    if not bitmap or not bits.value:
        return None
    ctypes.memmove(bits, pixels, len(pixels))
    return bitmap


def apply_menu_icons(
    icon: object,
    specs: Sequence[MenuIconSpec],
    size: int,
) -> bool:
    """Attach the rendered icons to the native tray menu entries.

    The entries are matched on the start of their label because the tray menu
    is rebuilt whenever the dynamic labels change. Every entry first receives
    a transparent icon so that the labels keep the same column.
    """

    menu = _native_menu(icon)
    if menu is None:
        return False
    labels = _menu_labels(menu)
    applied = False
    transparent = _cached_bitmap(MenuIcon(), size)
    for index, label in labels:
        if (
            label
            and transparent is not None
            and _attach_bitmap(menu, index, transparent)
        ):
            applied = True
    for spec in specs:
        index = _find_item(labels, spec.prefix)
        if index is None:
            continue
        bitmap = _cached_bitmap(spec.icon, size)
        if bitmap is None:
            continue
        if _attach_bitmap(menu, index, bitmap):
            applied = True
    return applied


def _native_menu(icon: object) -> int | None:
    """Return the native menu handle owned by the tray icon."""

    handle = getattr(icon, "_menu_handle", None)
    if not isinstance(handle, tuple) or not handle:
        return None
    menu = handle[0]
    if isinstance(menu, int) and menu > 0:
        return menu
    return None


def _menu_labels(menu: int) -> list[tuple[int, str]]:
    """Return the label of every entry of the native menu."""

    user32 = _user32()
    count = cast(_MenuCountFunction, user32.GetMenuItemCount)(menu)
    get_menu_string = cast(_MenuStringFunction, user32.GetMenuStringW)
    labels: list[tuple[int, str]] = []
    for index in range(count):
        buffer = ctypes.create_unicode_buffer(256)
        length = get_menu_string(menu, index, buffer, 256, _MF_BYPOSITION)
        labels.append((index, ctypes.wstring_at(buffer) if length else ""))
    return labels


def _find_item(labels: Sequence[tuple[int, str]], prefix: str) -> int | None:
    """Return the index of the entry whose label starts with the prefix."""

    for index, label in labels:
        if label.startswith(prefix):
            return index
    return None


def _attach_bitmap(menu: int, index: int, bitmap: int) -> bool:
    """Attach one alpha blended bitmap to a native menu entry.

    Only the item bitmap is attached: setting the unchecked bitmap as well
    makes the shell draw the same icon twice.
    """

    info = _MenuItemInfo()
    info.cbSize = ctypes.sizeof(_MenuItemInfo)
    info.fMask = _MIIM_BITMAP
    info.hbmpItem = bitmap
    set_menu_item_info = cast(_SetMenuItemInfoFunction, _user32().SetMenuItemInfoW)
    return set_menu_item_info(menu, index, True, ctypes.byref(info))


@cache
def _cached_bitmap(icon: MenuIcon, size: int) -> int | None:
    """Return the cached bitmap for one icon, creating it when needed."""

    return create_menu_bitmap(icon, size)


def _draw_glyph(draw: ImageDraw.ImageDraw, icon: MenuIcon, scale: int) -> None:
    """Draw one menu glyph centered in the icon square."""

    font_path = _menu_font_path()
    if font_path is None or not icon.glyph:
        return
    font = ImageFont.truetype(str(font_path), round(scale * 0.74))
    left, top, right, bottom = draw.textbbox((0, 0), icon.glyph, font=font)
    x = (scale - (right - left)) / 2 - left
    y = (scale - (bottom - top)) / 2 - top
    draw.text((x, y), icon.glyph, font=font, fill=_rgba(icon.color))


def _rgba(color: str) -> tuple[int, int, int, int]:
    """Convert a hexadecimal color into an RGBA tuple."""

    value = color.lstrip("#")
    if len(value) == 3:
        value = "".join(channel * 2 for channel in value)
    if len(value) != 6:
        return (255, 255, 255, 255)
    red = int(value[0:2], 16)
    green = int(value[2:4], 16)
    blue = int(value[4:6], 16)
    return (red, green, blue, 255)


def _premultiplied_bgra(image: Image.Image) -> bytes:
    """Convert an RGBA image into pre-multiplied BGRA pixels."""

    raw = image.convert("RGBA").tobytes()
    data = bytearray()
    for offset in range(0, len(raw), 4):
        red, green, blue, alpha = raw[offset : offset + 4]
        data += bytes(
            (
                blue * alpha // 255,
                green * alpha // 255,
                red * alpha // 255,
                alpha,
            )
        )
    return bytes(data)


@cache
def _menu_font_path() -> Path | None:
    """Return the font that provides the tray menu glyphs."""

    root = Path(os.environ.get("WINDIR", r"C:\Windows"))
    candidate = root / "Fonts" / _MENU_FONT_FILE
    return candidate if candidate.exists() else None


def _window_dpi(window: int) -> int:
    """Return the DPI of one window, falling back to the base DPI."""

    if window <= 0:
        return _BASE_DPI
    try:
        get_dpi_for_window = _user32().GetDpiForWindow
    except AttributeError:
        return _BASE_DPI
    dpi = cast(_DpiFunction, get_dpi_for_window)(window)
    return dpi if dpi > 0 else _BASE_DPI


@cache
def _user32() -> ctypes.CDLL:
    """Return the loaded user32 library."""

    library = ctypes.WinDLL("user32", use_last_error=True)
    library.GetMenuItemCount.argtypes = (wintypes.HMENU,)
    library.GetMenuItemCount.restype = ctypes.c_int
    library.GetMenuStringW.argtypes = (
        wintypes.HMENU,
        wintypes.UINT,
        ctypes.c_wchar_p,
        ctypes.c_int,
        wintypes.UINT,
    )
    library.GetMenuStringW.restype = ctypes.c_int
    library.SetMenuItemInfoW.argtypes = (
        wintypes.HMENU,
        wintypes.UINT,
        wintypes.BOOL,
        ctypes.c_void_p,
    )
    library.SetMenuItemInfoW.restype = wintypes.BOOL
    return library


@cache
def _gdi32() -> ctypes.CDLL:
    """Return the loaded gdi32 library."""

    library = ctypes.WinDLL("gdi32", use_last_error=True)
    library.CreateDIBSection.argtypes = (
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    library.CreateDIBSection.restype = wintypes.HBITMAP
    return library
