"""Own the browser window that shows the ModelGlot Admin page.

The desktop shell starts one dedicated browser instance with a private profile so
it can remember the process id, reuse the same window on every tray click and
close only that window when ModelGlot quits.
"""

import ctypes
import os
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from functools import lru_cache
from pathlib import Path
from typing import Protocol, cast

from loguru import logger

from modelglot.cli.process_registry import register_pid, unregister_pid
from modelglot.config.paths import browser_profile_dir_path

CHROMIUM_FAMILY = "chromium"
FIREFOX_FAMILY = "firefox"

_FOCUS_GRACE_SECONDS = 5.0
_TERMINATE_TIMEOUT_SECONDS = 5.0
_MAXIMIZE_TIMEOUT_SECONDS = 30.0
_MAXIMIZE_POLL_SECONDS = 0.25
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_WINDOWS_URL_ASSOCIATION_KEY = (
    r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice"
)


class AdminBrowser(Protocol):
    """Open the Admin page and own the window that shows it."""

    def open(self, url: str) -> bool: ...

    def close(self) -> None: ...


class BrowserLauncher(Protocol):
    """Start, focus, maximize and stop one dedicated browser instance."""

    def launch(self, url: str, profile_dir: Path) -> subprocess.Popen[bytes]: ...

    def focus(self, pid: int) -> bool: ...

    def maximize(self, pid: int) -> bool: ...

    def terminate(self, process: subprocess.Popen[bytes]) -> None: ...


class SystemAdminBrowser:
    """Open the Admin page with the platform default browser."""

    def open(self, url: str) -> bool:
        return webbrowser.open(url)

    def close(self) -> None:
        return None


class TrackedAdminBrowser:
    """Own one dedicated browser instance so the Admin window can be reused."""

    def __init__(self, launcher: BrowserLauncher, profile_dir: Path) -> None:
        self._launcher = launcher
        self._profile_dir = profile_dir
        self._lock = threading.Lock()
        self._process: subprocess.Popen[bytes] | None = None
        self._url: str | None = None
        self._started_at = 0.0

    @property
    def pid(self) -> int | None:
        """Return the process id of the owned browser instance, when one runs."""

        with self._lock:
            process = self._process
            if process is None or process.poll() is not None:
                return None
            return process.pid

    def open(self, url: str) -> bool:
        with self._lock:
            process = self._process
            if process is not None and process.poll() is None:
                if self._url == url:
                    if self._launcher.focus(process.pid):
                        return True
                    if time.monotonic() - self._started_at < _FOCUS_GRACE_SECONDS:
                        return True
                self._terminate(process)
                self._process = None
                self._url = None
            self._process = self._launcher.launch(url, self._profile_dir)
            register_pid(self._process.pid)
            self._url = url
            self._started_at = time.monotonic()
            self._maximize_when_ready(self._process)
            return True

    def close(self) -> None:
        with self._lock:
            process = self._process
            self._process = None
            self._url = None
        if process is not None:
            self._terminate(process)

    def _terminate(self, process: subprocess.Popen[bytes]) -> None:
        try:
            self._launcher.terminate(process)
        except Exception as exc:
            logger.debug("Could not close the Admin browser window: {}", exc)
        finally:
            unregister_pid(process.pid)

    def _maximize_when_ready(self, process: subprocess.Popen[bytes]) -> None:
        """Fill the screen with the Admin window once the browser creates it."""

        try:
            worker = threading.Thread(
                target=self._wait_for_window,
                args=(process,),
                name="modelglot-maximize-admin-window",
                daemon=True,
            )
            worker.start()
        except Exception as exc:
            logger.debug("Could not maximize the Admin browser window: {}", exc)

    def _wait_for_window(self, process: subprocess.Popen[bytes]) -> None:
        deadline = time.monotonic() + _MAXIMIZE_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                return
            try:
                if self._launcher.maximize(process.pid):
                    return
            except Exception as exc:
                logger.debug("Could not maximize the Admin browser window: {}", exc)
                return
            time.sleep(_MAXIMIZE_POLL_SECONDS)


class _WindowsBrowserLauncher:
    """Own one Chromium or Firefox instance started with a private profile."""

    def __init__(self, executable: Path, family: str) -> None:
        self._executable = executable
        self._family = family

    def launch(self, url: str, profile_dir: Path) -> subprocess.Popen[bytes]:
        profile_dir.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen(
            _browser_command(self._executable, self._family, profile_dir, url),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_CREATE_NO_WINDOW,
        )

    def focus(self, pid: int) -> bool:
        return _windows_focus_window(pid)

    def maximize(self, pid: int) -> bool:
        return _windows_maximize_window(pid)

    def terminate(self, process: subprocess.Popen[bytes]) -> None:
        from modelglot.cli.process_registry import kill_pid_tree_best_effort

        kill_pid_tree_best_effort(process.pid)
        _wait_for_exit(process)


class _MacosBrowserLauncher:
    """Own one Chromium or Firefox instance started with a private profile."""

    def __init__(self, executable: Path, family: str) -> None:
        self._executable = executable
        self._family = family

    def launch(self, url: str, profile_dir: Path) -> subprocess.Popen[bytes]:
        profile_dir.mkdir(parents=True, exist_ok=True)
        return subprocess.Popen(
            _browser_command(self._executable, self._family, profile_dir, url),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def focus(self, pid: int) -> bool:
        return _macos_focus_window(pid)

    def maximize(self, pid: int) -> bool:
        return _macos_maximize_window(pid)

    def terminate(self, process: subprocess.Popen[bytes]) -> None:
        _terminate_process_group(process)


def create_admin_browser() -> AdminBrowser:
    """Return the browser session used by the desktop shell."""

    launcher = _platform_launcher()
    if launcher is None:
        return SystemAdminBrowser()
    return TrackedAdminBrowser(launcher, browser_profile_dir_path())


def _platform_launcher() -> BrowserLauncher | None:
    if sys.platform == "win32":
        browser = _windows_browser()
        if browser is None:
            return None
        executable, family = browser
        return _WindowsBrowserLauncher(executable, family)
    if sys.platform == "darwin":
        browser = _macos_browser()
        if browser is None:
            return None
        executable, family = browser
        return _MacosBrowserLauncher(executable, family)
    return None


def _browser_command(
    executable: Path, family: str, profile_dir: Path, url: str
) -> list[str]:
    if family == FIREFOX_FAMILY:
        return [
            str(executable),
            "--no-remote",
            "--profile",
            str(profile_dir),
            "--new-window",
            url,
        ]
    return [
        str(executable),
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        f"--app={url}",
    ]


def _browser_family(executable: Path) -> str:
    return FIREFOX_FAMILY if "firefox" in executable.name.lower() else CHROMIUM_FAMILY


def _wait_for_exit(process: subprocess.Popen[bytes]) -> None:
    try:
        process.wait(timeout=_TERMINATE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        logger.debug("The Admin browser process did not exit in time.")


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError, PermissionError, OSError:
        try:
            process.terminate()
        except OSError:
            return
    _wait_for_exit(process)
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError, PermissionError, OSError:
            process.kill()


@lru_cache(maxsize=1)
def _windows_browser() -> tuple[Path, str] | None:
    """Return the Windows browser executable ModelGlot can own, if any."""

    for executable in _windows_browser_candidates():
        if executable.is_file():
            return executable, _browser_family(executable)
    return None


def _windows_browser_candidates() -> list[Path]:
    candidates: list[Path] = []
    command = _windows_default_browser_command()
    if command:
        executable = _executable_from_command(command)
        if executable is not None:
            candidates.append(executable)
    candidates.extend(_windows_known_browsers())
    return candidates


def _windows_default_browser_command() -> str | None:
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _WINDOWS_URL_ASSOCIATION_KEY
        ) as key:
            prog_id = cast(str, winreg.QueryValueEx(key, "ProgId")[0])
    except OSError:
        return None
    try:
        with winreg.OpenKey(
            winreg.HKEY_CLASSES_ROOT, rf"{prog_id}\shell\open\command"
        ) as key:
            command = cast(str, winreg.QueryValueEx(key, "")[0])
    except OSError:
        return None
    return command


def _windows_known_browsers() -> list[Path]:
    roots = [
        os.environ.get("PROGRAMFILES", ""),
        os.environ.get("PROGRAMFILES(X86)", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    relatives = [
        Path("Microsoft/Edge/Application/msedge.exe"),
        Path("Google/Chrome/Application/chrome.exe"),
        Path("BraveSoftware/Brave-Browser/Application/brave.exe"),
        Path("Mozilla Firefox/firefox.exe"),
    ]
    return [root / relative for root in roots if root for relative in relatives]


def _executable_from_command(command: str) -> Path | None:
    text = command.strip()
    if not text:
        return None
    if text.startswith('"'):
        end = text.find('"', 1)
        if end < 0:
            return None
        return Path(text[1:end])
    executable_end = text.lower().find(".exe")
    if executable_end >= 0:
        return Path(text[: executable_end + len(".exe")])
    head = text.split(" ", 1)[0]
    if not head:
        return None
    return Path(head)


def _windows_focus_window(pid: int) -> bool:
    """Bring the window owned by one browser process to the foreground."""

    handles = _windows_window_handles(pid)
    if not handles:
        return False
    user32 = _windows_user32()
    if user32 is None:
        return False
    for hwnd in handles:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)
        else:
            user32.ShowWindow(hwnd, 5)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        return True
    return False


def _windows_maximize_window(pid: int) -> bool:
    """Fill the screen with the window owned by one browser process."""

    handles = _windows_window_handles(pid)
    if not handles:
        return False
    user32 = _windows_user32()
    if user32 is None:
        return False
    for hwnd in handles:
        user32.ShowWindow(hwnd, 3)
        return True
    return False


def _windows_user32() -> ctypes.WinDLL | None:
    if sys.platform != "win32":
        return None
    try:
        return ctypes.WinDLL("user32", use_last_error=True)
    except AttributeError, OSError:
        return None


def _windows_window_handles(pid: int) -> list[int]:
    """Return the visible top-level windows owned by one process."""

    if sys.platform != "win32":
        return []
    from ctypes import wintypes

    user32 = _windows_user32()
    if user32 is None:
        return []
    handles: list[int] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd: int, _lparam: int) -> bool:
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            handles.append(hwnd)
        return True

    user32.EnumWindows(collect, 0)
    return handles


@lru_cache(maxsize=1)
def _macos_browser() -> tuple[Path, str] | None:
    """Return the macOS browser executable ModelGlot can own, if any."""

    roots = [Path("/Applications"), Path.home() / "Applications"]
    relatives = [
        ("Google Chrome.app/Contents/MacOS/Google Chrome", CHROMIUM_FAMILY),
        ("Microsoft Edge.app/Contents/MacOS/Microsoft Edge", CHROMIUM_FAMILY),
        ("Brave Browser.app/Contents/MacOS/Brave Browser", CHROMIUM_FAMILY),
        ("Firefox.app/Contents/MacOS/firefox", FIREFOX_FAMILY),
    ]
    for root in roots:
        for relative, family in relatives:
            executable = root / relative
            if executable.is_file():
                return executable, family
    return None


def _macos_focus_window(pid: int) -> bool:
    """Ask macOS to bring one browser process to the foreground."""

    return _run_osascript(
        'tell application "System Events" to set frontmost of '
        f"(first process whose unix id is {pid}) to true"
    )


def _macos_maximize_window(pid: int) -> bool:
    """Ask macOS to fill the screen with the window of one browser process."""

    script = f"""
tell application "System Events"
    set targetProcess to first process whose unix id is {pid}
    set frontmost of targetProcess to true
    try
        set value of attribute "AXFullScreen" of window 1 of targetProcess to true
    on error
        click (first button of window 1 of targetProcess whose subrole is "AXZoomButton")
    end try
end tell
"""
    return _run_osascript(script)


def _run_osascript(script: str) -> bool:
    if sys.platform != "darwin":
        return False
    try:
        completed = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            check=False,
            timeout=_TERMINATE_TIMEOUT_SECONDS,
        )
    except OSError, subprocess.SubprocessError:
        return False
    return completed.returncode == 0
