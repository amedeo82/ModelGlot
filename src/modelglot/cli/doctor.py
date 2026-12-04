"""Print and copy a shareable local diagnostic report."""

import argparse
import importlib
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from modelglot.runtime.diagnostics import collect_report

from .branding import print_header, print_rule, status_line
from .clipboard import ClipboardUnavailable, copy_text

_LABEL_WIDTH = 20


class _Arguments(argparse.Namespace):
    disconnect_integrations: bool


def _harness_display_name(name: str) -> str:
    try:
        module = importlib.import_module(f"modelglot.cli.launchers.{name}")
    except ImportError:
        return name
    spec = getattr(module, "SPEC", None)
    display_name = getattr(spec, "display_name", None)
    if isinstance(display_name, str) and display_name:
        return display_name
    return name


def _summary_rows(report: dict[str, Any]) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []

    configuration = report.get("configuration")
    configuration_status = "unavailable"
    if isinstance(configuration, dict):
        status = configuration.get("status")
        if isinstance(status, str):
            configuration_status = status
    rows.append(
        (
            "Configuration",
            configuration_status,
            "ok" if configuration_status == "available" else "fail",
        )
    )

    providers = report.get("providers")
    if isinstance(providers, dict):
        configured = sum(
            1
            for row in providers.values()
            if isinstance(row, dict) and row.get("configured")
        )
        rows.append(
            (
                "Providers",
                f"{configured} configured",
                "ok" if configured else "warn",
            )
        )

    titles = report.get("model_titles")
    if isinstance(titles, dict):
        state = titles.get("state")
        if isinstance(state, str):
            rows.append(
                (
                    "Model catalog",
                    state,
                    "ok" if state in {"fresh", "disabled"} else "warn",
                )
            )

    harnesses = report.get("harnesses")
    if isinstance(harnesses, dict):
        for name, value in harnesses.items():
            harness_status = value.get("status") if isinstance(value, dict) else None
            available = harness_status == "available"
            rows.append(
                (
                    _harness_display_name(name),
                    "ready" if available else "not found",
                    "ok" if available else "fail",
                )
            )
    return rows


def _print_summary(report: dict[str, Any]) -> None:
    rows = _summary_rows(report)
    for label, detail, tone in rows:
        status_line(
            label,
            detail,
            status=tone,
            label_width=_LABEL_WIDTH,
            stream=sys.stderr,
        )
    passed = sum(1 for row in rows if row[2] == "ok")
    warnings = sum(1 for row in rows if row[2] == "warn")
    failures = sum(1 for row in rows if row[2] == "fail")
    summary = f"{passed} passed  {warnings} warning  {failures} failed"
    print_rule(stream=sys.stderr)
    print(summary, file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="modelglot-doctor",
        description="Print and copy ModelGlot diagnostics for a bug report.",
    )
    parser.add_argument(
        "--disconnect-integrations",
        action="store_true",
        help="Disconnect recognized ModelGlot editor/app integrations before uninstalling.",
    )
    args = _Arguments()
    parser.parse_args(argv, namespace=args)
    if args.disconnect_integrations:
        from modelglot.harnesses.integration_cleanup import (
            IntegrationCleanupError,
            disconnect_integrations,
        )

        print_header(
            "modelglot doctor", detail="disconnect integrations", stream=sys.stderr
        )
        try:
            disconnect_integrations()
        except IntegrationCleanupError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(1) from None
        print("Disconnected recognized ModelGlot editor/app integrations.")
        return
    report = collect_report()
    version = report.get("version")
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    detail = stamp
    if isinstance(version, str) and version:
        detail = f"{version} · {stamp}"
    print_header("modelglot doctor", detail=detail, stream=sys.stderr)
    print_rule(stream=sys.stderr)
    print("", file=sys.stderr)
    _print_summary(report)
    print("", file=sys.stderr)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    sys.stdout.write(text)
    try:
        copy_text(text)
    except ClipboardUnavailable:
        print("Clipboard unavailable. Copy the JSON above manually.", file=sys.stderr)
    else:
        print("ModelGlot diagnostics copied to the clipboard.", file=sys.stderr)
