"""Native light and dark theme handling for the Windows system tray menu."""

import ctypes
import sys
from types import SimpleNamespace

import pytest

from modelglot.cli import windows_desktop_theme


def _pretend_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        windows_desktop_theme,
        "sys",
        SimpleNamespace(platform="win32"),
    )


def test_enable_system_theme_menu_requires_a_valid_handle() -> None:
    assert windows_desktop_theme.enable_system_theme_menu(0) is False


def test_enable_system_theme_menu_opts_the_window_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    modes: list[int] = []
    allowed: list[int] = []
    immersive: list[int] = []
    flushed: list[int] = []

    _pretend_windows(monkeypatch)

    def set_preferred_app_mode(mode: int) -> bool:
        modes.append(mode)
        return True

    def allow_dark_mode_for_window(hwnd: int) -> bool:
        allowed.append(hwnd)
        return True

    def set_immersive_dark_mode(hwnd: int) -> bool:
        immersive.append(hwnd)
        return True

    def flush_menu_themes() -> None:
        flushed.append(1)

    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_preferred_app_mode",
        set_preferred_app_mode,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_allow_dark_mode_for_window",
        allow_dark_mode_for_window,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_immersive_dark_mode",
        set_immersive_dark_mode,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "flush_menu_themes",
        flush_menu_themes,
    )

    assert windows_desktop_theme.enable_system_theme_menu(42) is True
    assert modes == [windows_desktop_theme._APP_MODE_ALLOW_DARK]
    assert allowed == [42]
    assert immersive == [42]
    assert flushed == [1]


def test_enable_system_theme_menu_reports_a_failed_opt_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pretend_windows(monkeypatch)

    def set_preferred_app_mode(_mode: int) -> bool:
        return False

    def allow_dark_mode_for_window(_hwnd: int) -> bool:
        return False

    def set_immersive_dark_mode(_hwnd: int) -> bool:
        return False

    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_preferred_app_mode",
        set_preferred_app_mode,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_allow_dark_mode_for_window",
        allow_dark_mode_for_window,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_immersive_dark_mode",
        set_immersive_dark_mode,
    )

    assert windows_desktop_theme.enable_system_theme_menu(42) is False


def test_enable_system_theme_menu_uses_the_modern_dwm_attribute(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pretend_windows(monkeypatch)

    def set_preferred_app_mode(_mode: int) -> bool:
        return False

    def allow_dark_mode_for_window(_hwnd: int) -> bool:
        return False

    def set_immersive_dark_mode(_hwnd: int) -> bool:
        return True

    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_preferred_app_mode",
        set_preferred_app_mode,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_allow_dark_mode_for_window",
        allow_dark_mode_for_window,
    )
    monkeypatch.setattr(
        windows_desktop_theme,
        "_set_immersive_dark_mode",
        set_immersive_dark_mode,
    )

    assert windows_desktop_theme.enable_system_theme_menu(42) is True


def test_missing_theme_library_is_reported_as_unsupported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def load_library(_name: str) -> None:
        return None

    monkeypatch.setattr(windows_desktop_theme, "_load_library", load_library)

    assert windows_desktop_theme._allow_dark_mode_for_window(42) is False
    assert windows_desktop_theme._set_preferred_app_mode(1) is False
    assert windows_desktop_theme.supports_system_theme_menu() is False


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native theme APIs")
def test_enable_system_theme_menu_applies_to_a_real_window() -> None:
    if not windows_desktop_theme.supports_system_theme_menu():
        pytest.skip("The installed Windows build does not expose the theme APIs")
    user32 = ctypes.CDLL("user32")
    create_window = user32.CreateWindowExW
    create_window.restype = ctypes.c_void_p
    create_window.argtypes = (
        ctypes.c_ulong,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_ulong,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )
    destroy_window = user32.DestroyWindow
    destroy_window.restype = ctypes.c_int
    destroy_window.argtypes = (ctypes.c_void_p,)

    handle: int = create_window(0, "STATIC", "", 0, 0, 0, 0, 0, None, None, None, None)
    try:
        assert handle
        assert windows_desktop_theme.enable_system_theme_menu(handle) is True
    finally:
        destroy_window(handle)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native theme APIs")
def test_flush_menu_themes_runs_without_errors() -> None:
    assert windows_desktop_theme.flush_menu_themes() is None
