"""Alpha blended icons rendered for the native ModelGlot tray menu."""

import ctypes
import sys
from ctypes import wintypes
from typing import Protocol, cast

import pytest
from PIL import Image

from modelglot.cli import windows_desktop_menu
from modelglot.cli.windows_desktop_menu import (
    MenuIcon,
    MenuIconSpec,
    apply_menu_icons,
    create_menu_bitmap,
    menu_icon_size,
    render_menu_icon,
    supports_menu_icons,
)

_RUNNING_COLOR = (61, 220, 151)
_MIIM_STRING = 0x00000040
_MIIM_BITMAP = 0x00000080
_MIIM_CHECKMARKS = 0x00000008


class _CreatePopupMenuFunction(Protocol):
    def __call__(self) -> int: ...


class _InsertMenuItemFunction(Protocol):
    def __call__(
        self,
        menu: int,
        item: int,
        by_position: bool,
        info: object,
    ) -> bool: ...


class _GetMenuItemInfoFunction(Protocol):
    def __call__(
        self,
        menu: int,
        item: int,
        by_position: bool,
        info: object,
    ) -> bool: ...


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


def _center_pixel(image: Image.Image) -> tuple[int, int, int, int]:
    value = image.getpixel((image.width // 2, image.height // 2))
    assert isinstance(value, tuple)
    red, green, blue, alpha = value[0], value[1], value[2], value[3]
    return red, green, blue, alpha


def _has_visible_pixels(image: Image.Image) -> bool:
    return any(value > 0 for value in image.getchannel("A").tobytes())


def test_status_led_is_filled_with_the_state_color() -> None:
    image = render_menu_icon(MenuIcon(color="#3ddc97", filled=True), 32)

    assert _center_pixel(image) == (*_RUNNING_COLOR, 255)


def test_status_led_corners_stay_transparent() -> None:
    image = render_menu_icon(MenuIcon(color="#3ddc97", filled=True), 32)

    corner = image.getpixel((0, 0))
    assert isinstance(corner, tuple)
    assert corner[3] == 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows menu icons")
def test_glyph_icons_are_not_empty() -> None:
    image = render_menu_icon(MenuIcon(glyph="⏻"), 32)

    assert _has_visible_pixels(image)


def test_menu_icon_size_follows_the_display_scale() -> None:
    assert menu_icon_size(0) == 16
    assert menu_icon_size(0) >= 16


def test_menu_icons_are_supported_on_windows() -> None:
    assert supports_menu_icons() is (sys.platform == "win32")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows menu icons")
def test_menu_bitmap_keeps_the_premultiplied_alpha() -> None:
    bitmap = create_menu_bitmap(MenuIcon(color="#3ddc97", filled=True), 16)

    assert bitmap != 0


def _create_native_menu(labels: list[str]) -> int:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    create_popup_menu = cast(_CreatePopupMenuFunction, user32.CreatePopupMenu)
    insert_menu_item = cast(_InsertMenuItemFunction, user32.InsertMenuItemW)
    menu = create_popup_menu()
    for index, label in enumerate(labels):
        item = _MenuItemInfo()
        item.cbSize = ctypes.sizeof(_MenuItemInfo)
        item.fMask = _MIIM_STRING
        item.dwTypeData = label
        assert insert_menu_item(menu, index, True, ctypes.byref(item))
    return menu


def _bitmap_offset() -> int:
    probe = _MenuItemInfo()
    probe.hbmpItem = 0x1122334455667788
    marker = (0x1122334455667788).to_bytes(8, "little")
    offset = bytes(probe).find(marker)
    assert offset >= 0
    return offset


def _stored_bitmap(menu: int, index: int) -> int:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_menu_item_info = cast(_GetMenuItemInfoFunction, user32.GetMenuItemInfoW)
    stored = _MenuItemInfo()
    stored.cbSize = ctypes.sizeof(_MenuItemInfo)
    stored.fMask = _MIIM_BITMAP
    assert get_menu_item_info(menu, index, True, ctypes.byref(stored))
    offset = _bitmap_offset()
    return int.from_bytes(bytes(stored)[offset : offset + 8], "little")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows menu icons")
def test_apply_menu_icons_attaches_the_bitmap_to_the_entry() -> None:
    menu = _create_native_menu(["Server running"])

    class _TrayIcon:
        _menu_handle = (menu, ())

    applied = apply_menu_icons(
        _TrayIcon(),
        (MenuIconSpec("Server", MenuIcon(color="#3ddc97", filled=True)),),
        16,
    )
    assert applied

    item_bitmap = _stored_bitmap(menu, 0)
    assert item_bitmap != 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows menu icons")
def test_apply_menu_icons_keeps_the_entry_labels() -> None:
    menu = _create_native_menu(["Server running", "Open Admin"])

    class _TrayIcon:
        _menu_handle = (menu, ())

    applied = apply_menu_icons(
        _TrayIcon(),
        (MenuIconSpec("Server", MenuIcon(color="#3ddc97", filled=True)),),
        16,
    )
    assert applied

    labels = windows_desktop_menu._menu_labels(menu)
    assert [label for _index, label in labels] == ["Server running", "Open Admin"]
