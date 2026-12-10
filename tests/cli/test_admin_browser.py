"""Contracts for the tracked Admin browser window used by the desktop shell."""

import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from modelglot.cli import admin_browser
from modelglot.cli.admin_browser import (
    CHROMIUM_FAMILY,
    FIREFOX_FAMILY,
    SystemAdminBrowser,
    TrackedAdminBrowser,
    _browser_command,
    _browser_family,
    _executable_from_command,
)


class FakeProcess:
    """Stand in for one launched browser process."""

    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.returncode: int | None = None

    def poll(self) -> int | None:
        return self.returncode


class FakeLauncher:
    """Record the browser calls a tracked Admin window makes."""

    def __init__(self, *, focusable: bool = True, maximizable: bool = True) -> None:
        self.focusable = focusable
        self.maximizable = maximizable
        self.launched: list[tuple[str, Path]] = []
        self.focused: list[int] = []
        self.maximized: list[int] = []
        self.terminated: list[int] = []
        self.processes: list[FakeProcess] = []

    def launch(self, url: str, profile_dir: Path) -> subprocess.Popen[bytes]:
        self.launched.append((url, profile_dir))
        process = FakeProcess(1000 + len(self.launched))
        self.processes.append(process)
        return cast(subprocess.Popen[bytes], process)

    def focus(self, pid: int) -> bool:
        self.focused.append(pid)
        return self.focusable

    def maximize(self, pid: int) -> bool:
        self.maximized.append(pid)
        return self.maximizable

    def terminate(self, process: subprocess.Popen[bytes]) -> None:
        self.terminated.append(process.pid)


def _wait_for(condition: Callable[[], bool], timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def test_tracked_browser_reuses_the_owned_window_instead_of_reopening_it(
    tmp_path: Path,
) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    assert browser.open("http://127.0.0.1:16969/admin") is True
    assert browser.open("http://127.0.0.1:16969/admin") is True

    assert len(launcher.launched) == 1
    assert launcher.focused == [1001]
    assert launcher.terminated == []
    assert browser.pid == 1001


def test_tracked_browser_relaunches_after_the_owned_window_is_closed(
    tmp_path: Path,
) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")
    launcher.processes[0].returncode = 0

    browser.open("http://127.0.0.1:16969/admin")

    assert len(launcher.launched) == 2
    assert launcher.focused == []
    assert browser.pid == 1002


def test_tracked_browser_replaces_the_window_when_the_admin_url_changes(
    tmp_path: Path,
) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")
    browser.open("http://127.0.0.1:17000/admin")

    assert [url for url, _profile in launcher.launched] == [
        "http://127.0.0.1:16969/admin",
        "http://127.0.0.1:17000/admin",
    ]
    assert launcher.terminated == [1001]


def test_tracked_browser_keeps_a_starting_window_instead_of_relaunching(
    tmp_path: Path,
) -> None:
    launcher = FakeLauncher(focusable=False)
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")
    browser.open("http://127.0.0.1:16969/admin")

    assert len(launcher.launched) == 1
    assert launcher.terminated == []


def test_tracked_browser_close_terminates_the_owned_window(tmp_path: Path) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")
    browser.close()

    assert launcher.terminated == [1001]
    assert browser.pid is None


def test_tracked_browser_maximizes_the_window_it_opens(tmp_path: Path) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")

    assert _wait_for(lambda: launcher.maximized == [1001])
    assert launcher.maximized == [1001]


def test_tracked_browser_keeps_trying_until_the_window_exists(tmp_path: Path) -> None:
    launcher = FakeLauncher(maximizable=False)
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")

    assert _wait_for(lambda: bool(launcher.maximized))
    assert launcher.maximized[0] == 1001


def test_tracked_browser_close_without_an_open_window_is_harmless(
    tmp_path: Path,
) -> None:
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.close()

    assert launcher.terminated == []


def test_tracked_browser_registers_the_owned_process_for_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registered: list[int] = []
    unregistered: list[int] = []
    monkeypatch.setattr("modelglot.cli.admin_browser.register_pid", registered.append)
    monkeypatch.setattr(
        "modelglot.cli.admin_browser.unregister_pid", unregistered.append
    )
    launcher = FakeLauncher()
    browser = TrackedAdminBrowser(launcher, tmp_path / "profile")

    browser.open("http://127.0.0.1:16969/admin")
    browser.close()

    assert registered == [1001]
    assert unregistered == [1001]


def test_system_browser_opens_the_url_without_owning_a_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened: list[str] = []

    def opener(url: str) -> bool:
        opened.append(url)
        return True

    monkeypatch.setattr("modelglot.cli.admin_browser.webbrowser.open", opener)
    browser = SystemAdminBrowser()

    assert browser.open("http://127.0.0.1:16969/admin") is True
    browser.close()

    assert opened == ["http://127.0.0.1:16969/admin"]


def test_chromium_browsers_use_a_private_profile_and_an_app_window(
    tmp_path: Path,
) -> None:
    command = _browser_command(
        Path("chrome.exe"), CHROMIUM_FAMILY, tmp_path / "profile", "http://host/admin"
    )

    assert command == [
        "chrome.exe",
        f"--user-data-dir={tmp_path / 'profile'}",
        "--no-first-run",
        "--no-default-browser-check",
        "--app=http://host/admin",
    ]


def test_firefox_browsers_use_a_private_profile_and_a_new_window(
    tmp_path: Path,
) -> None:
    command = _browser_command(
        Path("firefox.exe"), FIREFOX_FAMILY, tmp_path / "profile", "http://host/admin"
    )

    assert command == [
        "firefox.exe",
        "--no-remote",
        "--profile",
        str(tmp_path / "profile"),
        "--new-window",
        "http://host/admin",
    ]


@pytest.mark.parametrize(
    ("executable", "expected"),
    [
        ("chrome.exe", CHROMIUM_FAMILY),
        ("msedge.exe", CHROMIUM_FAMILY),
        ("firefox.exe", FIREFOX_FAMILY),
    ],
)
def test_browser_family_follows_the_executable(executable: str, expected: str) -> None:
    assert _browser_family(Path(executable)) == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (
            '"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --single-argument %1',
            Path("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"),
        ),
        (
            "C:\\Program Files\\Mozilla Firefox\\firefox.exe -osint -url %1",
            Path("C:\\Program Files\\Mozilla Firefox\\firefox.exe"),
        ),
        ("", None),
    ],
)
def test_executable_is_read_from_the_registration_command(
    command: str, expected: Path | None
) -> None:
    assert _executable_from_command(command) == expected


def test_unsupported_platforms_fall_back_to_the_system_browser(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert isinstance(admin_browser.create_admin_browser(), SystemAdminBrowser)
