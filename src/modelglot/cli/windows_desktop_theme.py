"""Native light and dark theme handling for the Windows system tray menu."""

import ctypes
import sys
from ctypes import CDLL, c_int, c_long, c_ulong, c_void_p
from typing import Protocol, cast


class _IntFunction(Protocol):
    def __call__(self, value: int) -> int: ...


class _VoidFunction(Protocol):
    def __call__(self) -> None: ...


class _OrdinalLibrary(Protocol):
    def __getitem__(self, ordinal: int) -> object: ...


_APP_MODE_ALLOW_DARK = 1
_ORDINAL_REFRESH_IMMERSIVE_COLOR_POLICY = 104
_ORDINAL_SET_PREFERRED_APP_MODE = 135
_ORDINAL_FLUSH_MENU_THEMES = 136
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY = 19
_S_OK = 0


def enable_system_theme_menu(hwnd: int) -> bool:
    """Opt a native window into the Windows light and dark application theme.

    The system tray menu is drawn by the Windows shell, so it only follows
    the system light or dark choice when the application opted into the dark
    app mode and the window owning the menu is marked as theme aware. The
    opt-in applies to this process only and never changes the preference
    stored in the registry for the whole system.
    """

    if sys.platform != "win32" or hwnd <= 0:
        return False
    applied = _set_preferred_app_mode(_APP_MODE_ALLOW_DARK)
    if _allow_dark_mode_for_window(hwnd):
        applied = True
    if _set_immersive_dark_mode(hwnd):
        applied = True
    _refresh_immersive_color_policy()
    flush_menu_themes()
    return applied


def flush_menu_themes() -> None:
    """Drop the cached menu themes so the next menu follows the app mode."""

    if sys.platform != "win32":
        return
    library = _load_library("uxtheme.dll")
    if library is None:
        return
    function = _ordinal_function(library, _ORDINAL_FLUSH_MENU_THEMES)
    if function is None:
        return
    cast(_VoidFunction, function)()


def supports_system_theme_menu() -> bool:
    """Return whether the installed Windows build exposes the theme APIs."""

    if sys.platform != "win32":
        return False
    uxtheme = _load_library("uxtheme.dll")
    if (
        uxtheme is not None
        and _ordinal_function(
            uxtheme,
            _ORDINAL_SET_PREFERRED_APP_MODE,
        )
        is not None
    ):
        return True
    dwmapi = _load_library("dwmapi.dll")
    return dwmapi is not None and hasattr(dwmapi, "DwmSetWindowAttribute")


def _set_preferred_app_mode(mode: int) -> bool:
    """Select the app mode that lets the native menus follow the system."""

    library = _load_library("uxtheme.dll")
    if library is None:
        return False
    function = _ordinal_function(library, _ORDINAL_SET_PREFERRED_APP_MODE)
    if function is None:
        return False
    cast(_IntFunction, function)(mode)
    return True


def _allow_dark_mode_for_window(hwnd: int) -> bool:
    """Mark a window as theme aware through the uxtheme entry points."""

    library = _load_library("uxtheme.dll")
    if library is None:
        return False
    try:
        allow_dark_mode_for_window = library.AllowDarkModeForWindow
    except AttributeError:
        allow_dark_mode_for_window = None
    if allow_dark_mode_for_window is not None:
        allow_dark_mode_for_window.restype = c_int
        allow_dark_mode_for_window.argtypes = (c_void_p, c_int)
        result: int = allow_dark_mode_for_window(c_void_p(hwnd), 1)
        return bool(result)
    try:
        telemetry_variant = library.AllowDarkModeForWindowWithTelemetryId
    except AttributeError:
        return False
    telemetry_variant.restype = c_int
    telemetry_variant.argtypes = (c_void_p, c_int, c_ulong)
    result = telemetry_variant(c_void_p(hwnd), 1, 0)
    return bool(result)


def _set_immersive_dark_mode(hwnd: int) -> bool:
    """Mark a window as theme aware through the Windows 11 DWM attribute."""

    library = _load_library("dwmapi.dll")
    if library is None:
        return False
    try:
        set_window_attribute = library.DwmSetWindowAttribute
    except AttributeError:
        return False
    set_window_attribute.restype = c_long
    set_window_attribute.argtypes = (c_void_p, c_ulong, c_void_p, c_ulong)
    value = c_int(1)
    for attribute in (
        _DWMWA_USE_IMMERSIVE_DARK_MODE,
        _DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY,
    ):
        outcome: int = set_window_attribute(
            c_void_p(hwnd),
            c_ulong(attribute),
            c_void_p(ctypes.addressof(value)),
            c_ulong(ctypes.sizeof(value)),
        )
        if outcome == _S_OK:
            return True
    return False


def _refresh_immersive_color_policy() -> None:
    """Ask the shell to reread the current system color policy."""

    library = _load_library("uxtheme.dll")
    if library is None:
        return
    function = _ordinal_function(library, _ORDINAL_REFRESH_IMMERSIVE_COLOR_POLICY)
    if function is None:
        return
    cast(_VoidFunction, function)()


def _ordinal_function(library: CDLL, ordinal: int) -> object | None:
    """Return a uxtheme export resolved through its stable ordinal."""

    try:
        return cast(_OrdinalLibrary, library)[ordinal]
    except ValueError, AttributeError:
        return None


def _load_library(name: str) -> CDLL | None:
    try:
        return ctypes.WinDLL(name, use_last_error=True)
    except AttributeError, OSError:
        return None
