"""Lightweight entry points for installed ModelGlot commands."""

import sys
from collections.abc import Sequence

from modelglot.core.version import package_version


def serve(argv: Sequence[str] | None = None) -> None:
    """Start the FastAPI server (registered as ``modelglot-server``)."""
    if _print_version_if_requested(argv):
        return

    # Keep the server composition root off metadata-only command paths.
    from modelglot.cli.commands import serve as run_server

    args = sys.argv[1:] if argv is None else argv
    run_server(console_logging="--auto-started" not in args)


def _print_version_if_requested(argv: Sequence[str] | None) -> bool:
    args = sys.argv[1:] if argv is None else argv
    if "--version" not in args:
        return False
    print(f"modelglot {package_version()}")
    return True


def doctor(argv: Sequence[str] | None = None) -> None:
    """Print and copy a local diagnostic report (registered as ``modelglot-doctor``)."""
    if _print_version_if_requested(argv):
        return
    from modelglot.cli.doctor import main

    main(argv)


def optimizers(argv: Sequence[str] | None = None) -> None:
    """Manage ModelGlot-owned components (registered as ``modelglot-optimizers``)."""
    if _print_version_if_requested(argv):
        return
    from modelglot.cli.optimizers import run

    args = sys.argv[1:] if argv is None else argv
    raise SystemExit(run(args))


def cleanup(argv: Sequence[str] | None = None) -> None:
    """Replay the install manifest (registered as ``modelglot-cleanup``)."""
    if _print_version_if_requested(argv):
        return
    from modelglot.cli.cleanup import run

    args = sys.argv[1:] if argv is None else argv
    raise SystemExit(run(args))
