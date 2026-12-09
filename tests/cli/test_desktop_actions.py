"""Cross-process routing for desktop notification actions."""

import json
from pathlib import Path

import pytest

from modelglot.cli.desktop_actions import (
    KNOWN_ACTIONS,
    LATER_ACTION,
    OPEN_LOGS_ACTION,
    UPDATE_NOW_ACTION,
    action_mailbox_path,
    action_uri,
    consume_actions,
    parse_action_uri,
    queue_action,
)


@pytest.mark.parametrize("action", KNOWN_ACTIONS)
def test_action_uri_round_trips(action: str) -> None:
    assert parse_action_uri(action_uri(action)) == action


def test_action_uri_rejects_unknown_actions() -> None:
    with pytest.raises(ValueError, match="Unknown ModelGlot desktop action"):
        action_uri("drop-tables")


@pytest.mark.parametrize(
    "value",
    [
        "",
        "modelglot://",
        "modelglot://drop-tables",
        "https://modelglot/update-now",
        "update-now",
    ],
)
def test_parse_action_uri_ignores_unknown_values(value: str) -> None:
    assert parse_action_uri(value) is None


def test_queue_action_writes_one_payload(tmp_path: Path) -> None:
    target = queue_action(UPDATE_NOW_ACTION, directory=tmp_path)

    assert target.parent == tmp_path
    payload: object = json.loads(target.read_text(encoding="utf-8"))
    assert payload == {"action": UPDATE_NOW_ACTION}


def test_queue_action_rejects_unknown_actions(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown ModelGlot desktop action"):
        queue_action("drop-tables", directory=tmp_path)


def test_consume_actions_returns_and_removes_queued_actions(tmp_path: Path) -> None:
    queue_action(UPDATE_NOW_ACTION, directory=tmp_path)
    queue_action(OPEN_LOGS_ACTION, directory=tmp_path)

    assert consume_actions(directory=tmp_path) == [
        UPDATE_NOW_ACTION,
        OPEN_LOGS_ACTION,
    ]
    assert consume_actions(directory=tmp_path) == []
    assert list(tmp_path.iterdir()) == []


def test_consume_actions_ignores_malformed_payloads(tmp_path: Path) -> None:
    (tmp_path / "broken.json").write_text("not json", encoding="utf-8")
    (tmp_path / "unknown.json").write_text(
        json.dumps({"action": "drop-tables"}), encoding="utf-8"
    )
    (tmp_path / "empty.json").write_text(json.dumps({}), encoding="utf-8")
    queue_action(LATER_ACTION, directory=tmp_path)

    assert consume_actions(directory=tmp_path) == [LATER_ACTION]
    assert list(tmp_path.iterdir()) == []


def test_consume_actions_without_mailbox_returns_nothing(tmp_path: Path) -> None:
    assert consume_actions(directory=tmp_path / "missing") == []


def test_action_mailbox_lives_in_the_modelglot_config(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        "modelglot.cli.desktop_actions.config_dir_path",
        lambda: tmp_path / ".modelglot",
    )

    assert action_mailbox_path() == tmp_path / ".modelglot" / "desktop-actions"
