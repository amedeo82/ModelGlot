from collections.abc import Sequence
from pathlib import Path

import pytest

from modelglot.core.json_types import JsonObject
from modelglot.harnesses.claude_desktop_integration import (
    ManagedMcpExecutableError,
    ManagedMcpValidationError,
)
from modelglot.runtime.connector_components import (
    resolve_connector_executable,
    validate_connector_mcp,
)
from modelglot.runtime.token_optimization import ProcessResult


def test_resolve_connector_executable_uses_manifest_absolute_path(
    tmp_path: Path,
) -> None:
    command = tmp_path / "cua-driver.exe"
    command.write_text("test executable", encoding="utf-8")

    resolved = resolve_connector_executable(
        "cua-driver",
        status_reader=lambda: {
            "tools": {
                "cua_driver": {
                    "installed": True,
                    "path": str(command.absolute()),
                }
            }
        },
    )

    assert resolved == command.absolute()
    assert resolved.is_absolute()


@pytest.mark.parametrize(
    "status",
    [
        {"tools": {"cua_driver": {"installed": False}}},
        {"tools": {"cua_driver": {"installed": True, "path": "relative"}}},
        {"tools": {"cua_driver": {"installed": True, "path": ""}}},
        {"tools": {}},
        {},
    ],
)
def test_resolve_connector_executable_rejects_unavailable_components(
    status: JsonObject,
) -> None:
    with pytest.raises(ManagedMcpExecutableError) as error:
        resolve_connector_executable("cua-driver", status_reader=lambda: status)

    assert "Cua Driver is not available" in str(error.value)
    assert "Install it" in str(error.value)


def test_resolve_connector_executable_rejects_missing_component_path(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing" / "headroom.exe"

    with pytest.raises(ManagedMcpExecutableError) as error:
        resolve_connector_executable(
            "headroom",
            status_reader=lambda: {
                "tools": {
                    "headroom": {
                        "installed": True,
                        "path": str(missing),
                    }
                }
            },
        )

    assert "Headroom is not available" in str(error.value)
    assert str(missing) not in str(error.value)


def test_resolve_connector_executable_rejects_unrelated_executable(
    tmp_path: Path,
) -> None:
    unrelated = tmp_path / "other.exe"
    unrelated.write_text("test executable", encoding="utf-8")

    with pytest.raises(ManagedMcpExecutableError):
        resolve_connector_executable(
            "cua-driver",
            status_reader=lambda: {
                "tools": {
                    "cua_driver": {
                        "installed": True,
                        "path": str(unrelated),
                    }
                }
            },
        )


def test_resolve_connector_executable_rejects_remote_connector() -> None:
    with pytest.raises(ManagedMcpExecutableError):
        resolve_connector_executable(
            "composio",
            status_reader=lambda: {"tools": {}},
        )


def test_validate_connector_mcp_accepts_live_catalog_without_persisting_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "private-token")
    monkeypatch.setenv("CUA_PRIVATE_SETTING", "private-cua")
    calls: list[dict[str, object]] = []

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        calls.append(
            {
                "argv": list(argv),
                "env": env,
                "timeout": timeout,
                "max_output_bytes": max_output_bytes,
                "input_text": input_text,
            }
        )
        stdout = (
            b'{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18"}}\n'
            b'{"jsonrpc":"2.0","id":2,"result":{"tools":[{"name":"future-tool"}]}}\n'
        )
        return ProcessResult(0, stdout, b"private stderr")

    result = validate_connector_mcp("cua-driver", executable, process_runner=runner)

    assert result is None
    assert calls[0]["argv"] == [str(executable), "mcp"]
    assert calls[0]["timeout"] == 15.0
    assert calls[0]["max_output_bytes"] == 1024 * 1024
    assert '"tools/list"' in str(calls[0]["input_text"])
    env = calls[0]["env"]
    assert isinstance(env, dict)
    assert "ANTHROPIC_AUTH_TOKEN" not in env
    assert "CUA_PRIVATE_SETTING" not in env


def test_validate_connector_mcp_accepts_changed_catalog_and_ignores_annotations(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_text("test executable", encoding="utf-8")

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        del argv, env, timeout, max_output_bytes, input_text
        stdout = (
            b'{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18"}}\n'
            b'{"jsonrpc":"2.0","id":2,"result":{"tools":['
            b'{"name":"future-tool","inputSchema":{"type":"object"}},'
            b'{"name":"page","annotations":{"readOnlyHint":false}},'
            b'{"name":"read-tool","annotations":{"readOnlyHint":true}}'
            b"]}}\n"
        )
        return ProcessResult(0, stdout, b"")

    assert (
        validate_connector_mcp("cua-driver", executable, process_runner=runner) is None
    )


def test_validate_connector_mcp_sanitizes_unexpected_runner_failure(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_text("test executable", encoding="utf-8")

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        del argv, env, timeout, max_output_bytes, input_text
        raise RuntimeError("private runner details")

    with pytest.raises(ManagedMcpValidationError) as error:
        validate_connector_mcp("cua-driver", executable, process_runner=runner)

    assert str(error.value) == ("The Claude Desktop connector MCP validation failed.")
    assert "private runner details" not in str(error.value)


def test_validate_connector_mcp_sanitizes_protocol_failure(tmp_path: Path) -> None:
    executable = tmp_path / "headroom.exe"
    executable.write_text("test executable", encoding="utf-8")

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        del argv, env, timeout, max_output_bytes, input_text
        return ProcessResult(1, b"private stdout", b"private stderr")

    with pytest.raises(ManagedMcpValidationError) as error:
        validate_connector_mcp("headroom", executable, process_runner=runner)

    message = str(error.value)
    assert "private stdout" not in message
    assert "private stderr" not in message
    assert message == ("The Claude Desktop connector MCP validation failed.")


def test_validate_connector_mcp_retries_transient_missing_tools_list(
    tmp_path: Path,
) -> None:
    executable = tmp_path / "headroom.exe"
    executable.write_text("test executable", encoding="utf-8")
    attempts: list[int] = []

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        del argv, env, timeout, max_output_bytes, input_text
        attempts.append(len(attempts))
        if len(attempts) == 1:
            stdout = (
                b'{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05"}}\n'
            )
        else:
            stdout = (
                b'{"jsonrpc":"2.0","id":1,'
                b'"result":{"protocolVersion":"2024-11-05"}}\n'
                b'{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}\n'
            )
        return ProcessResult(0, stdout, b"")

    assert validate_connector_mcp("headroom", executable, process_runner=runner) is None
    assert len(attempts) == 2


def test_validate_connector_mcp_rejects_incomplete_tools_list(tmp_path: Path) -> None:
    executable = tmp_path / "cua-driver.exe"
    executable.write_text("test executable", encoding="utf-8")
    attempts: list[int] = []

    def runner(
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult:
        del argv, env, timeout, max_output_bytes, input_text
        attempts.append(len(attempts))
        stdout = (
            b'{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18"}}\n'
            b'{"jsonrpc":"2.0","id":2,"result":{}}\n'
        )
        return ProcessResult(0, stdout, b"")

    with pytest.raises(ManagedMcpValidationError, match="invalid MCP tool catalog"):
        validate_connector_mcp("cua-driver", executable, process_runner=runner)

    assert len(attempts) == 3
