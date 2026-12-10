"""Lightweight entrypoint for the optional ModelGlot desktop shell."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from modelglot.cli.desktop_actions import KNOWN_ACTIONS, parse_action_uri, queue_action
from modelglot.cli.desktop_assets import export_app_icon
from modelglot.config.logging_config import configure_logging
from modelglot.config.paths import server_log_path
from modelglot.core.windows_dpi import enable_dpi_awareness

_ACTION_ARGUMENT = "--toast-action"


def launch(argv: Sequence[str] | None = None) -> None:
    """Export installer assets, forward desktop actions, or launch the tray."""

    args = tuple(sys.argv[1:] if argv is None else argv)
    if len(args) == 2 and args[0] == "--export-icon":
        export_app_icon(Path(args[1]))
        return
    action = _requested_action(args)
    if action is not None:
        _forward_action(action)
        return
    if args == ("--install-macos-app",) and sys.platform == "darwin":
        from modelglot.cli.macos_app import install

        try:
            install()
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"Could not install the macOS app: {error}", file=sys.stderr)
            raise SystemExit(1) from error
        return
    auto_started = args == ("--auto-started",)
    if args and not auto_started:
        print(
            f"Usage: modelglot-desktop [--export-icon PATH] [{_ACTION_ARGUMENT} ACTION]",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if sys.platform not in {"darwin", "win32"}:
        print("ModelGlot Desktop is supported on Windows and macOS.", file=sys.stderr)
        raise SystemExit(1)

    configure_logging(server_log_path())
    enable_dpi_awareness()

    from modelglot.cli.desktop_tray import launch as launch_tray

    launch_tray(auto_started=auto_started)


def _requested_action(args: Sequence[str]) -> str | None:
    """Return the desktop action requested by the command line, if any."""

    if len(args) == 1:
        return parse_action_uri(args[0])
    if len(args) == 2 and args[0] == _ACTION_ARGUMENT:
        requested = args[1].strip().lower()
        return requested if requested in KNOWN_ACTIONS else None
    return None


def _forward_action(action: str) -> None:
    """Hand one desktop action to the running ModelGlot instance."""

    try:
        queue_action(action)
    except OSError as error:
        print(
            f"Could not forward the ModelGlot desktop action: {error}", file=sys.stderr
        )
        raise SystemExit(1) from error
