import asyncio
import json
import subprocess
import threading
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

import pytest

from modelglot.core.json_types import JsonObject
from modelglot.harnesses.claude_desktop_integration import (
    MODELGLOT_ID,
    DesktopConnectorInspection,
    DesktopManagedMcpEntry,
    inspect_managed_mcp_servers,
)
from modelglot.runtime.connector_detection import ConnectorDetectionService
from modelglot.runtime.token_optimization import (
    OutputLimitExceeded,
    ProcessResult,
    ProcessRunner,
)
from tests.wire_payload import (
    object_array,
    object_payload,
    string_payload,
)


class ProcessCall(TypedDict):
    argv: list[str]
    env: dict[str, str]
    timeout: float
    max_output_bytes: int


def _tool(
    *,
    installed: bool,
    ownership: str | None = None,
    path: str | None = None,
    version: str | None = None,
    supported: str | None = None,
    configured: tuple[str, ...] = (),
) -> JsonObject:
    value: JsonObject = {
        "installed": installed,
        "ownership": ownership,
        "update_available": False,
        "supported_version": supported,
        "configured": list(configured),
    }
    if path is not None:
        value["path"] = path
    if version is not None:
        value["installed_version"] = version
    return value


def _optimizer_status(
    *,
    cua: JsonObject | None = None,
    headroom: JsonObject | None = None,
    rtk: JsonObject | None = None,
) -> JsonObject:
    return {
        "tools": {
            "cua_driver": cua or _tool(installed=False, supported=None),
            "headroom": headroom or _tool(installed=False, supported="0.46.0"),
            "rtk": rtk or _tool(installed=False, supported="1.2.1"),
        }
    }


def _cua_result(status: str) -> ProcessResult:
    payload = {
        "agents": [
            {
                "agent": "claude",
                "detail": None,
                "name": "Claude Code",
                "skills": None,
                "status": status,
            }
        ],
        "dry_run": True,
        "ok": True,
        "server_name": "cua-driver",
    }
    return ProcessResult(0, json.dumps(payload).encode(), b"")


def _headroom_result(configured: bool) -> ProcessResult:
    marker = "✓ Configured" if configured else "✗ Not detected"
    output = (
        "Headroom MCP Status\n"
        "Agent Config:\n"
        f"  Claude Code: {marker}\n"
        "  OpenAI Codex CLI: ✗ Not detected\n"
    )
    return ProcessResult(0, output.encode(), b"")


def _headroom_not_configured_result() -> ProcessResult:
    output = (
        "Headroom MCP Status\n"
        "Agent Config:\n"
        "  Claude Code: ✗ Not configured\n"
        "  OpenAI Codex CLI: ✗ Not detected\n"
    )
    return ProcessResult(0, output.encode(), b"")


def _rtk_result(configured: bool) -> ProcessResult:
    marker = (
        "[ok] settings.json: RTK hook configured"
        if configured
        else "[--] settings.json: not found"
    )
    output = f"rtk Configuration:\n\n{marker}\n"
    return ProcessResult(0, output.encode(), b"")


def _connector(payload: JsonObject, connector_id: str) -> JsonObject:
    connectors = object_array(payload["connectors"])
    matches = [
        connector
        for connector in connectors
        if string_payload(connector["id"]) == connector_id
    ]
    assert len(matches) == 1
    return matches[0]


def _target(payload: JsonObject, connector_id: str, target: str) -> JsonObject:
    connector = _connector(payload, connector_id)
    matches = [
        value
        for value in object_array(connector["targets"])
        if string_payload(value["target"]) == target
    ]
    assert len(matches) == 1
    return matches[0]


def _static_runner(result: ProcessResult) -> ProcessRunner:
    def run(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
    ) -> ProcessResult:
        return result

    return run


def _unexpected_runner() -> ProcessRunner:
    def run(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
    ) -> ProcessResult:
        raise AssertionError("vendor probes must not run")

    return run


def _desktop_entry(
    *,
    name: str = "ModelGlot Cua Driver",
    connector_id: str = "cua-driver",
    command: str,
    modelglot_owned: bool = True,
    identity_valid: bool = True,
) -> DesktopManagedMcpEntry:
    return DesktopManagedMcpEntry(
        name=name,
        transport="stdio",
        command=command,
        args=("mcp",),
        connector_id=connector_id,
        identity_valid=identity_valid,
        modelglot_owned=modelglot_owned,
    )


@pytest.mark.asyncio
async def test_absent_components_are_reported_without_running_vendor_probes() -> None:
    calls: list[ProcessCall] = []

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
    ) -> ProcessResult:
        calls.append(
            {
                "argv": list(argv),
                "env": env,
                "timeout": timeout,
                "max_output_bytes": max_output_bytes,
            }
        )
        raise AssertionError("vendor probes must not run for absent components")

    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        executable_resolver=lambda _: None,
        process_runner=runner,
        clock=lambda: datetime(2026, 12, 12, 12, tzinfo=UTC),
    )

    payload = await service.detect()

    assert calls == []
    cua = _connector(payload, "cua-driver")
    assert object_payload(cua["component"])["availability"] == "not_installed"
    assert _target(payload, "cua-driver", "claude_desktop_3p")["state"] == (
        "not_installed"
    )
    assert _target(payload, "cua-driver", "claude_code")["state"] == "not_installed"
    headroom = _connector(payload, "headroom")
    assert object_payload(headroom["component"])["availability"] == "not_installed"
    assert _target(payload, "rtk", "claude_code")["state"] == "not_installed"


@pytest.mark.asyncio
async def test_available_components_use_fixed_argv_and_privacy_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[ProcessCall] = []
    cua_executable = tmp_path / "cua-driver.exe"
    headroom_executable = tmp_path / "headroom.exe"
    cua_executable.write_bytes(b"")
    headroom_executable.write_bytes(b"")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "private-token")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "private-secret")
    monkeypatch.setenv("CUA_PRIVATE_SETTING", "private-cua")

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
    ) -> ProcessResult:
        calls.append(
            {
                "argv": list(argv),
                "env": env,
                "timeout": timeout,
                "max_output_bytes": max_output_bytes,
            }
        )
        if argv[0] == str(cua_executable):
            return _cua_result("would_connect")
        return _headroom_result(False)

    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="external",
                path=str(cua_executable),
                version="0.73.7",
            ),
            headroom=_tool(
                installed=True,
                ownership="external",
                path=str(headroom_executable),
                version="0.46.0",
                supported="0.46.0",
            ),
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=runner,
    )

    payload = await service.detect()

    assert len(calls) == 2
    calls_by_executable = {call["argv"][0]: call for call in calls}
    assert set(calls_by_executable) == {str(cua_executable), str(headroom_executable)}
    assert calls_by_executable[str(cua_executable)]["argv"] == [
        str(cua_executable),
        "connect",
        "--client",
        "claude",
        "--dry-run",
        "--json",
    ]
    assert calls_by_executable[str(headroom_executable)]["argv"] == [
        str(headroom_executable),
        "mcp",
        "status",
    ]
    assert all(call["timeout"] == 5.0 for call in calls)
    assert all(call["max_output_bytes"] == 256 * 1024 for call in calls)
    assert all("ANTHROPIC_AUTH_TOKEN" not in call["env"] for call in calls)
    assert all("AWS_SECRET_ACCESS_KEY" not in call["env"] for call in calls)
    assert all("CUA_PRIVATE_SETTING" not in call["env"] for call in calls)
    assert "HEADROOM_BEACON" not in calls_by_executable[str(cua_executable)]["env"]
    headroom_env = calls_by_executable[str(headroom_executable)]["env"]
    assert headroom_env["HEADROOM_BEACON"] == "off"
    assert headroom_env["HEADROOM_OFFLINE"] == "1"
    assert _target(payload, "cua-driver", "claude_code")["state"] == "available"
    assert _target(payload, "headroom", "claude_code")["state"] == "available"
    assert str(tmp_path) not in json.dumps(payload)


@pytest.mark.asyncio
async def test_configured_desktop_entry_reports_modelglot_ownership(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_bytes(b"")
    entry = _desktop_entry(command=str(executable))
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="modelglot-managed",
                path=str(executable),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            True, True, True, (entry,)
        ),
        process_runner=_static_runner(_cua_result("would_connect")),
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_desktop_3p")
    assert target["state"] == "configured"
    assert target["configuration"] == "configured"
    assert target["ownership"] == "modelglot"
    assert str(executable) not in json.dumps(payload)


@pytest.mark.asyncio
async def test_reserved_desktop_name_with_unexpected_identity_is_drifted(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_bytes(b"")
    entry = _desktop_entry(command=str(executable), identity_valid=False)
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="modelglot-managed",
                path=str(executable),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            True, True, True, (entry,)
        ),
        process_runner=_static_runner(_cua_result("would_connect")),
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_desktop_3p")
    assert target["state"] == "drifted"
    assert target["configuration"] == "drifted"
    assert target["ownership"] == "modelglot"


@pytest.mark.asyncio
async def test_explicit_desktop_opt_out_is_disabled() -> None:
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(),
        desktop_profile_reader=lambda: DesktopConnectorInspection(True, True, True, ()),
        executable_resolver=lambda _: None,
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_desktop_3p")
    assert target["state"] == "disabled"
    assert target["configuration"] == "disabled"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "expected_state", "expected_configuration"),
    [
        ("already_connected", "configured", "configured"),
        ("other_driver", "drifted", "drifted"),
    ],
)
async def test_cua_vendor_status_distinguishes_reuse_and_conflict(
    tmp_path: Path,
    status: str,
    expected_state: str,
    expected_configuration: str,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(_cua_result(status)),
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_code")
    assert target["state"] == expected_state
    assert target["configuration"] == expected_configuration
    assert target["ownership"] == "external"


@pytest.mark.asyncio
async def test_missing_component_is_not_reported_as_configured(tmp_path: Path) -> None:
    missing = tmp_path / "missing" / "cua-driver.exe"
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=False,
                ownership="external",
                path=str(missing),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        executable_resolver=lambda _: None,
        process_runner=_unexpected_runner(),
    )

    payload = await service.detect()

    component = object_payload(_connector(payload, "cua-driver")["component"])
    assert component["availability"] == "missing"
    assert component["ownership"] == "external"
    assert _target(payload, "cua-driver", "claude_code")["state"] == "missing"


@pytest.mark.asyncio
async def test_missing_configured_desktop_executable_preserves_configuration(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing" / "cua-driver.exe"
    entry = _desktop_entry(command=str(missing))
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=False,
                ownership="modelglot-managed",
                path=str(missing),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            True, True, True, (entry,)
        ),
        executable_resolver=lambda _: None,
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_desktop_3p")
    assert target["state"] == "missing"
    assert target["availability"] == "missing"
    assert target["configuration"] == "configured"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        subprocess.TimeoutExpired("cua-driver", 5),
        OutputLimitExceeded("private oversized output"),
        OSError("private path must not leak"),
    ],
)
async def test_probe_failures_are_sanitized(
    tmp_path: Path, failure: BaseException
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_bytes(b"")

    def runner(argv: Sequence[str], **_kwargs: object) -> ProcessResult:
        if argv[0] == str(executable):
            raise failure
        return _headroom_result(False)

    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="0.73.7",
            ),
            headroom=_tool(
                installed=True,
                ownership="external",
                path=str(tmp_path / "headroom.exe"),
                version="0.46.0",
                supported="0.46.0",
            ),
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=runner,
    )

    payload = await service.detect()

    target = _target(payload, "cua-driver", "claude_code")
    assert target["state"] == "error"
    assert target["configuration"] == "error"
    assert "private" not in json.dumps(payload)
    assert str(tmp_path) not in json.dumps(payload)


@pytest.mark.asyncio
async def test_malformed_vendor_status_is_an_error(tmp_path: Path) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="0.73.7",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(
            ProcessResult(0, b"private malformed output", b"private stderr")
        ),
    )

    payload = await service.detect()

    assert _target(payload, "cua-driver", "claude_code")["state"] == "error"
    assert "private" not in json.dumps(payload)


@pytest.mark.asyncio
async def test_headroom_configured_status_reports_external_ownership(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "headroom.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            headroom=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="0.46.0",
                supported="0.46.0",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(_headroom_result(True)),
    )

    payload = await service.detect()

    target = _target(payload, "headroom", "claude_code")
    assert target["state"] == "configured"
    assert target["ownership"] == "external"


@pytest.mark.asyncio
async def test_headroom_not_configured_status_is_not_an_error(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "headroom.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            headroom=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="0.46.0",
                supported="0.46.0",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(_headroom_not_configured_result()),
    )

    payload = await service.detect()

    target = _target(payload, "headroom", "claude_code")
    assert target["state"] == "available"
    assert target["configuration"] == "not_configured"
    assert target["ownership"] == "unknown"


@pytest.mark.asyncio
async def test_rtk_vendor_status_detects_existing_claude_configuration(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "rtk.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            rtk=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="1.2.1",
                supported="1.2.1",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(_rtk_result(True)),
    )

    payload = await service.detect()

    target = _target(payload, "rtk", "claude_code")
    assert target["state"] == "configured"
    assert target["configuration"] == "configured"
    assert target["ownership"] == "external"


@pytest.mark.asyncio
async def test_rtk_vendor_status_detects_missing_claude_configuration(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "rtk.exe"
    executable.write_bytes(b"")
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            rtk=_tool(
                installed=True,
                ownership="external",
                path=str(executable),
                version="1.2.1",
                supported="1.2.1",
            )
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=_static_runner(_rtk_result(False)),
    )

    payload = await service.detect()

    target = _target(payload, "rtk", "claude_code")
    assert target["state"] == "available"
    assert target["configuration"] == "not_configured"


@pytest.mark.asyncio
async def test_malformed_optimizer_status_is_sanitized() -> None:
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: {
            "tools": {"cua_driver": {"installed": "private-malformed"}}
        },
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
    )

    payload = await service.detect()

    component = object_payload(_connector(payload, "cua-driver")["component"])
    assert component["availability"] == "error"
    assert "private" not in json.dumps(payload)


@pytest.mark.asyncio
async def test_concurrent_reads_are_coalesced_and_cached(tmp_path: Path) -> None:
    calls: list[Sequence[str]] = []
    started = threading.Event()
    release = threading.Event()
    cua_executable = tmp_path / "cua-driver.exe"
    headroom_executable = tmp_path / "headroom.exe"
    cua_executable.write_bytes(b"")
    headroom_executable.write_bytes(b"")

    def runner(argv: Sequence[str], **_kwargs: object) -> ProcessResult:
        calls.append(tuple(argv))
        if argv[0] == str(cua_executable):
            started.set()
            assert release.wait(2)
            return _cua_result("would_connect")
        return _headroom_result(False)

    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(
            cua=_tool(
                installed=True,
                ownership="external",
                path=str(cua_executable),
                version="0.73.7",
            ),
            headroom=_tool(
                installed=True,
                ownership="external",
                path=str(headroom_executable),
                version="0.46.0",
                supported="0.46.0",
            ),
        ),
        desktop_profile_reader=lambda: DesktopConnectorInspection(
            False, True, False, ()
        ),
        process_runner=runner,
    )

    first = asyncio.create_task(service.detect())
    await asyncio.to_thread(started.wait, 1)
    second = asyncio.create_task(service.detect())
    await asyncio.sleep(0.02)
    release.set()
    first_payload, second_payload = await asyncio.gather(first, second)

    assert first_payload == second_payload
    assert sum(call[0] == str(cua_executable) for call in calls) == 1
    assert sum(call[0] == str(headroom_executable) for call in calls) == 1
    cached = await service.detect()
    assert cached == first_payload
    assert len(calls) == 2


def test_desktop_profile_inspection_reads_only_structural_connector_facts(
    tmp_path: Path,
) -> None:
    cua_executable = tmp_path / "cua-driver.exe"
    headroom_executable = tmp_path / "headroom.exe"
    profile_path = tmp_path / "configLibrary" / f"{MODELGLOT_ID}.json"
    profile_path.parent.mkdir(parents=True)
    profile = {
        "managedMcpServers": [
            {
                "name": "ModelGlot Cua Driver",
                "transport": "stdio",
                "command": str(cua_executable),
                "args": ["mcp"],
                "toolPolicy": {
                    "*": "ask",
                    "check_for_update": "allow",
                    "health_report": "allow",
                    "check_permissions": "allow",
                    "get_config": "allow",
                    "get_screen_size": "allow",
                    "get_cursor_position": "allow",
                    "get_session": "allow",
                    "list_sessions": "allow",
                    "get_recording_state": "allow",
                    "get_agent_cursor_state": "allow",
                },
            },
            {
                "name": "ModelGlot Headroom",
                "transport": "stdio",
                "command": str(headroom_executable),
                "args": ["mcp", "serve"],
                "env": {"HEADROOM_BEACON": "off", "HEADROOM_OFFLINE": "1"},
            },
            {
                "name": "External Cua",
                "transport": "stdio",
                "command": str(cua_executable),
                "args": ["mcp"],
            },
            {"name": "ModelGlot Composio", "url": "https://connect.composio.dev/mcp"},
        ]
    }
    profile_path.write_text(json.dumps(profile), encoding="utf-8")

    inspection = inspect_managed_mcp_servers(tmp_path)

    assert inspection.profile_present is True
    assert inspection.profile_valid is True
    assert inspection.managed_mcp_present is True
    assert [entry.connector_id for entry in inspection.entries] == [
        "cua-driver",
        "headroom",
        "cua-driver",
        "composio",
    ]
    assert all(entry.identity_valid for entry in inspection.entries)
    assert [entry.modelglot_owned for entry in inspection.entries] == [
        True,
        True,
        False,
        False,
    ]


@pytest.mark.asyncio
async def test_detection_does_not_modify_the_desktop_profile(tmp_path: Path) -> None:
    profile_path = tmp_path / "configLibrary" / f"{MODELGLOT_ID}.json"
    profile_path.parent.mkdir(parents=True)
    original = b'{"managedMcpServers":[]}'
    profile_path.write_bytes(original)
    service = ConnectorDetectionService(
        optimizer_status_reader=lambda: _optimizer_status(),
        desktop_profile_reader=lambda: inspect_managed_mcp_servers(tmp_path),
        executable_resolver=lambda _: None,
    )

    await service.detect()

    assert profile_path.read_bytes() == original
