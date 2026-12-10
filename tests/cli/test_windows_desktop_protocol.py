"""Per-user protocol registration for ModelGlot Windows toast actions."""

import sys
from pathlib import Path

import pytest

from modelglot.cli import windows_desktop_protocol


class FakeKey:
    def __init__(self, path: str, written: dict[str, dict[str, str]]) -> None:
        self.path = path
        self.written = written
        written.setdefault(path, {})

    def __enter__(self) -> FakeKey:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    KEY_WRITE = 0x20006
    REG_SZ = 1

    def __init__(self) -> None:
        self.written: dict[str, dict[str, str]] = {}

    def CreateKeyEx(self, _root: str, path: str, *_args: object) -> FakeKey:
        return FakeKey(path, self.written)

    def SetValueEx(
        self, key: FakeKey, name: str, _reserved: int, _kind: int, value: str
    ) -> None:
        key.written[key.path].update({name or "": value})


def test_protocol_command_points_at_the_desktop_launcher(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    launcher = tmp_path / "modelglot-desktop.exe"
    launcher.write_bytes(b"")
    monkeypatch.setattr(
        windows_desktop_protocol,
        "desktop_launcher_path",
        lambda: launcher,
    )

    command = windows_desktop_protocol.protocol_command()

    assert command == f'"{launcher}" "%1"'


def test_protocol_command_is_unavailable_without_the_desktop_launcher(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        windows_desktop_protocol,
        "desktop_launcher_path",
        lambda: tmp_path / "python.exe",
    )

    assert windows_desktop_protocol.protocol_command() is None


def test_register_protocol_writes_the_user_registry_keys(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    launcher = tmp_path / "modelglot-desktop.exe"
    launcher.write_bytes(b"")
    monkeypatch.setattr(
        windows_desktop_protocol,
        "desktop_launcher_path",
        lambda: launcher,
    )
    fake_winreg = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    assert windows_desktop_protocol.register_protocol() is True
    written = fake_winreg.written
    assert written[r"Software\Classes\modelglot"]["URL Protocol"] == ""
    assert written[r"Software\Classes\modelglot"][""] == (
        "URL:ModelGlot Desktop Action"
    )
    assert written[r"Software\Classes\modelglot\shell\open\command"][""] == (
        f'"{launcher}" "%1"'
    )


def test_register_protocol_fails_without_the_desktop_launcher(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        windows_desktop_protocol,
        "desktop_launcher_path",
        lambda: tmp_path / "python.exe",
    )

    assert windows_desktop_protocol.register_protocol() is False


def test_register_protocol_fails_without_the_windows_registry(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    launcher = tmp_path / "modelglot-desktop.exe"
    launcher.write_bytes(b"")
    monkeypatch.setattr(
        windows_desktop_protocol,
        "desktop_launcher_path",
        lambda: launcher,
    )
    monkeypatch.setitem(sys.modules, "winreg", None)

    assert windows_desktop_protocol.register_protocol() is False
