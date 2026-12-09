"""Cross-process routing for desktop notification actions."""

import json
import os
import time
import uuid
from pathlib import Path
from typing import cast

from loguru import logger

from modelglot.config.paths import config_dir_path

PROTOCOL_SCHEME = "modelglot"
UPDATE_NOW_ACTION = "update-now"
LATER_ACTION = "later"
OPEN_LOGS_ACTION = "open-logs"
KNOWN_ACTIONS = (UPDATE_NOW_ACTION, LATER_ACTION, OPEN_LOGS_ACTION)
ACTION_MAILBOX_DIRNAME = "desktop-actions"
_ACTION_SUFFIX = ".json"


def action_uri(action_id: str) -> str:
    """Return the URI that activates one desktop action."""

    if action_id not in KNOWN_ACTIONS:
        raise ValueError(f"Unknown ModelGlot desktop action: {action_id}")
    return f"{PROTOCOL_SCHEME}://{action_id}"


def parse_action_uri(value: str) -> str | None:
    """Return the known action encoded in a ModelGlot action URI."""

    prefix = f"{PROTOCOL_SCHEME}://"
    if not value.lower().startswith(prefix):
        return None
    action_id = value[len(prefix) :].strip("/").lower()
    if action_id not in KNOWN_ACTIONS:
        return None
    return action_id


def action_mailbox_path() -> Path:
    """Return the directory that carries desktop actions to the running app."""

    return config_dir_path() / ACTION_MAILBOX_DIRNAME


def queue_action(action_id: str, *, directory: Path | None = None) -> Path:
    """Queue one desktop action for the running ModelGlot instance."""

    if action_id not in KNOWN_ACTIONS:
        raise ValueError(f"Unknown ModelGlot desktop action: {action_id}")
    mailbox = directory if directory is not None else action_mailbox_path()
    mailbox.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns():020d}-{uuid.uuid4().hex}{_ACTION_SUFFIX}"
    target = mailbox / name
    temporary = mailbox / f".{name}.tmp"
    temporary.write_text(json.dumps({"action": action_id}), encoding="utf-8")
    os.replace(temporary, target)
    return target


def consume_actions(*, directory: Path | None = None) -> list[str]:
    """Return and remove the desktop actions queued for this instance."""

    mailbox = directory if directory is not None else action_mailbox_path()
    if not mailbox.is_dir():
        return []
    actions: list[str] = []
    for entry in sorted(mailbox.glob(f"*{_ACTION_SUFFIX}")):
        try:
            parsed: object = json.loads(entry.read_text(encoding="utf-8"))
        except OSError, ValueError:
            logger.warning("Could not read a queued ModelGlot desktop action")
            _remove(entry)
            continue
        if not isinstance(parsed, dict):
            logger.warning("Ignored a malformed ModelGlot desktop action")
            _remove(entry)
            continue
        action_id = cast(dict[str, object], parsed).get("action")
        if not isinstance(action_id, str) or action_id not in KNOWN_ACTIONS:
            logger.warning("Ignored an unknown ModelGlot desktop action")
            _remove(entry)
            continue
        actions.append(action_id)
        _remove(entry)
    return actions


def _remove(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Could not consume a queued ModelGlot desktop action")
