"""Forwarding of desktop notification actions to the running desktop shell."""

import pytest

from modelglot.cli import desktop_entrypoint
from modelglot.cli.desktop_actions import OPEN_LOGS_ACTION, UPDATE_NOW_ACTION


@pytest.fixture
def queued(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    actions: list[str] = []

    def record(action: str) -> None:
        actions.append(action)

    monkeypatch.setattr(desktop_entrypoint, "queue_action", record)
    return actions


def test_action_uri_is_forwarded_to_the_running_instance(queued: list[str]) -> None:
    desktop_entrypoint.launch(("modelglot://update-now",))

    assert queued == [UPDATE_NOW_ACTION]


def test_explicit_action_argument_is_forwarded(queued: list[str]) -> None:
    desktop_entrypoint.launch(("--toast-action", OPEN_LOGS_ACTION))

    assert queued == [OPEN_LOGS_ACTION]


def test_unknown_action_argument_is_rejected(
    queued: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as error:
        desktop_entrypoint.launch(("--toast-action", "drop-tables"))

    assert error.value.code == 2
    assert "Usage" in capsys.readouterr().err
    assert queued == []


def test_action_forwarding_never_starts_the_tray(
    queued: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(_auto_started: bool) -> None:
        raise AssertionError("the tray must not start for a forwarded action")

    monkeypatch.setattr("modelglot.cli.desktop_tray.launch", fail)

    desktop_entrypoint.launch(("modelglot://open-logs",))

    assert queued == [OPEN_LOGS_ACTION]
