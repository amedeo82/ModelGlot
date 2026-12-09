"""Opening local ModelGlot paths with the platform file manager."""

import subprocess
from pathlib import Path

import pytest

from modelglot.cli import desktop_links


@pytest.mark.parametrize(
    ("platform", "command"),
    [
        ("win32", "explorer"),
        ("darwin", "open"),
        ("linux", "xdg-open"),
    ],
)
def test_open_in_file_manager_uses_the_platform_command(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    platform: str,
    command: str,
) -> None:
    calls: list[list[str]] = []

    def capture(args: list[str], **_kwargs: object) -> None:
        calls.append(list(args))

    monkeypatch.setattr(desktop_links.sys, "platform", platform)
    monkeypatch.setattr(desktop_links.subprocess, "Popen", capture)

    desktop_links.open_in_file_manager(tmp_path / "logs")

    assert calls == [[command, str(tmp_path / "logs")]]


def test_open_in_file_manager_reports_a_missing_command(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise FileNotFoundError("xdg-open")

    monkeypatch.setattr(desktop_links.sys, "platform", "linux")
    monkeypatch.setattr(desktop_links.subprocess, "Popen", fail)

    with pytest.raises(OSError):
        desktop_links.open_in_file_manager(tmp_path)


def test_open_in_file_manager_keeps_the_file_manager_output_hidden(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: dict[str, object] = {}

    def capture(args: list[str], **kwargs: object) -> None:
        captured["args"] = args
        captured.update(kwargs)

    monkeypatch.setattr(desktop_links.sys, "platform", "darwin")
    monkeypatch.setattr(desktop_links.subprocess, "Popen", capture)

    desktop_links.open_in_file_manager(tmp_path)

    assert captured["stdout"] is subprocess.DEVNULL
    assert captured["stderr"] is subprocess.DEVNULL
