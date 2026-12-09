"""Command line interface for ModelGlot's install manifest and cleanup.

``modelglot-cleanup`` is the bridge between the installers and the uninstallers.
The installers record what they installed; the uninstallers replay that record
in reverse so that teardown mirrors setup.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from modelglot.cli.install_manifest import (
    COMPONENT_IDS,
    CleanupError,
    CleanupExecutor,
    Component,
    Manifest,
    ManifestStore,
    Ownership,
    Removal,
    component_order,
    teardown_path,
    write_teardown_plan,
)
from modelglot.core.json_types import JsonObject


class _Arguments(argparse.Namespace):
    command: str
    json_output: bool
    dry_run: bool
    identifier: str
    ownership: str
    method: str
    order: int | None
    remove_path: list[str] | None
    remove_npm_global: list[str] | None
    remove_uv_tool: list[str] | None
    remove_path_entry: list[str] | None
    defer: list[str] | None


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser for ``modelglot-cleanup``."""

    parser = argparse.ArgumentParser(
        prog="modelglot-cleanup",
        description="Record and replay the artifacts installed by ModelGlot's setup.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    record = commands.add_parser(
        "record", help="Record one installed component and its removal plan."
    )
    record.add_argument("--id", dest="identifier", required=True, choices=COMPONENT_IDS)
    record.add_argument(
        "--ownership",
        required=True,
        choices=("modelglot-managed", "external"),
    )
    record.add_argument("--method", dest="method", required=True)
    record.add_argument("--order", dest="order", type=int, default=None)
    record.add_argument(
        "--remove-path", dest="remove_path", action="append", default=None
    )
    record.add_argument(
        "--remove-npm-global", dest="remove_npm_global", action="append", default=None
    )
    record.add_argument(
        "--remove-uv-tool", dest="remove_uv_tool", action="append", default=None
    )
    record.add_argument(
        "--remove-path-entry", dest="remove_path_entry", action="append", default=None
    )

    show = commands.add_parser("show", help="Show the recorded install manifest.")
    show.add_argument("--json", action="store_true", dest="json_output")

    run = commands.add_parser(
        "run", help="Remove the components ModelGlot installed, in reverse order."
    )
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--json", action="store_true", dest="json_output")
    run.add_argument(
        "--defer",
        action="append",
        default=None,
        help="Defer one component's removal to the uninstall script.",
    )
    return parser


def _record(args: _Arguments, store: ManifestStore) -> int:
    removals: list[Removal] = []
    removals.extend(
        Removal("delete-path", str(Path(target).expanduser()))
        for target in args.remove_path or ()
    )
    removals.extend(
        Removal("npm-global", package) for package in args.remove_npm_global or ()
    )
    removals.extend(Removal("uv-tool", tool) for tool in args.remove_uv_tool or ())
    removals.extend(
        Removal("path-entry", str(Path(directory).expanduser()))
        for directory in args.remove_path_entry or ()
    )
    order = args.order if args.order is not None else component_order(args.identifier)
    component = Component(
        id=args.identifier,
        ownership=cast("Ownership", args.ownership),
        install_method=args.method,
        install_order=order,
        removals=tuple(removals),
    )
    store.record(component)
    print(
        f"{component.id}: recorded {component.ownership} "
        f"with {len(component.removals)} removal step(s)."
    )
    print(f"manifest: {store.path}")
    return 0


def _print_manifest(manifest: Manifest) -> None:
    if not manifest.components:
        print("No installed components are recorded.")
        return
    for component in manifest.ordered():
        print(
            f"{component.id}: {component.ownership} "
            f"({component.install_method}, order {component.install_order})"
        )
        for removal in component.removals:
            print(f"  - {removal.kind}: {removal.target}")


def _print_report(payload: JsonObject) -> None:
    results = payload.get("results")
    if isinstance(results, dict):
        for name, raw in results.items():
            entries = raw if isinstance(raw, list) else []
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                action = entry.get("action")
                message = entry.get("message")
                suffix = f": {message}" if isinstance(message, str) else ""
                print(f"{name}: {action}{suffix}")
    deferred = payload.get("deferred")
    if isinstance(deferred, list):
        for entry in deferred:
            if not isinstance(entry, dict):
                continue
            print(
                f"{entry.get('component')}: deferred "
                f"({entry.get('kind')}: {entry.get('target')})"
            )


def run(argv: Sequence[str] | None = None) -> int:
    """Execute the requested cleanup command."""

    args = cast("_Arguments", build_parser().parse_args(argv))
    store = ManifestStore()
    try:
        if args.command == "record":
            return _record(args, store)
        if args.command == "show":
            manifest = store.load()
            if args.json_output:
                print(json.dumps(manifest.as_json(), indent=2, sort_keys=True))
            else:
                print(f"manifest: {store.path}")
                _print_manifest(manifest)
            return 0
        manifest = store.load()
        executor = CleanupExecutor()
        deferred = tuple(args.defer or ())
        report = executor.run(manifest, dry_run=args.dry_run, deferred=deferred)
        payload = report.as_json()
        if args.json_output:
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            _print_report(payload)
        if report.deferred:
            write_teardown_plan(teardown_path(), report.deferred)
            if not args.json_output:
                print(f"teardown plan: {teardown_path()}")
        if report.failed:
            print(
                "Cleanup failed for: " + ", ".join(report.failed),
                file=sys.stderr,
            )
            return 1
        return 0
    except CleanupError as exc:
        if args.json_output:
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 1
