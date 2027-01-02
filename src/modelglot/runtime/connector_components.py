"""Runtime resolution for local connector component executables."""

import json
import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol, cast

from modelglot.cli.optimizers import OptimizerError, OptimizerManager
from modelglot.config.connector_catalog import CONNECTOR_CATALOG
from modelglot.core.json_types import JsonObject, JsonValue
from modelglot.harnesses.claude_desktop_integration import (
    ManagedMcpExecutableError,
    ManagedMcpValidationError,
)
from modelglot.runtime.token_optimization import (
    OutputLimitExceeded,
    ProcessResult,
    run_bounded_process,
)

_OptimizerStatusReader = Callable[[], JsonObject]


class McpProcessRunner(Protocol):
    def __call__(
        self,
        argv: Sequence[str],
        *,
        env: dict[str, str],
        timeout: float,
        max_output_bytes: int,
        input_text: str | None = None,
    ) -> ProcessResult: ...


def resolve_connector_executable(
    connector_id: str,
    *,
    status_reader: _OptimizerStatusReader | None = None,
) -> Path:
    """Resolve an installed connector to its absolute component executable."""

    definition = CONNECTOR_CATALOG.get(connector_id)
    tool = definition.optimizer_tool if definition is not None else None
    display_name = {
        "cua-driver": "Cua Driver",
        "headroom": "Headroom",
    }.get(connector_id, connector_id)
    if tool is None:
        raise ManagedMcpExecutableError(
            f"{display_name} is not a local connector component. Install it before "
            "enabling the Claude Desktop connector."
        )
    reader = OptimizerManager().status if status_reader is None else status_reader
    try:
        status = reader()
    except OptimizerError, OSError:
        raise ManagedMcpExecutableError(
            f"{display_name} is not available. Install it before enabling the "
            "Claude Desktop connector."
        ) from None
    tools = status.get("tools")
    record = tools.get(tool) if isinstance(tools, dict) else None
    if not isinstance(record, dict) or record.get("installed") is not True:
        raise ManagedMcpExecutableError(
            f"{display_name} is not available. Install it before enabling the "
            "Claude Desktop connector."
        )
    path_value = record.get("path")
    if not isinstance(path_value, str) or not path_value.strip():
        raise ManagedMcpExecutableError(
            f"{display_name} is not available. Install it before enabling the "
            "Claude Desktop connector."
        )
    command = Path(path_value).expanduser()
    expected_names = {
        "cua-driver": {"cua-driver", "cua-driver.exe"},
        "headroom": {"headroom", "headroom.exe"},
    }.get(connector_id, set())
    if (
        not command.is_absolute()
        or not command.is_file()
        or command.name.lower() not in expected_names
    ):
        raise ManagedMcpExecutableError(
            f"{display_name} is not available. Install it before enabling the "
            "Claude Desktop connector."
        )
    return command.absolute()


def _connector_process_env(connector_id: str) -> dict[str, str]:
    allowed = {
        "APPDATA",
        "COMSPEC",
        "HOME",
        "LANG",
        "LOCALAPPDATA",
        "NO_COLOR",
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "TEMP",
        "TERM",
        "TMP",
        "USERPROFILE",
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in allowed or key.upper().startswith(("LC_", "XDG_"))
    }
    if connector_id == "headroom":
        env["HEADROOM_BEACON"] = "off"
        env["HEADROOM_OFFLINE"] = "1"
    return env


def _mcp_requests(connector_id: str) -> str:
    protocol_version = "2025-06-18" if connector_id == "cua-driver" else "2024-11-05"
    capabilities: JsonObject = {}
    params: JsonObject = {}
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": protocol_version,
                "capabilities": capabilities,
                "clientInfo": {"name": "modelglot-connector-check", "version": "1"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": params,
        },
    ]
    return "".join(json.dumps(request) + "\n" for request in requests)


def _validated_mcp_responses(stdout: bytes) -> None:
    responses: dict[int, JsonObject] = {}
    try:
        for line in stdout.splitlines():
            if not line.strip():
                continue
            value: JsonValue = json.loads(line)
            if isinstance(value, dict) and isinstance(value.get("id"), int):
                responses[value["id"]] = cast(JsonObject, value)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ManagedMcpValidationError(
            "The Claude Desktop connector returned invalid MCP protocol output."
        ) from exc
    initialize = responses.get(1)
    tools = responses.get(2)
    if not initialize or not isinstance(initialize.get("result"), dict):
        raise ManagedMcpValidationError(
            "The Claude Desktop connector did not complete MCP initialize."
        )
    if not tools or not isinstance(tools.get("result"), dict):
        raise ManagedMcpValidationError(
            "The Claude Desktop connector did not complete MCP tools/list."
        )
    tool_result = cast(JsonObject, tools["result"])
    if not isinstance(tool_result.get("tools"), list):
        raise ManagedMcpValidationError(
            "The Claude Desktop connector returned an invalid MCP tool catalog."
        )


_MAX_VALIDATION_ATTEMPTS = 3


def validate_connector_mcp(
    connector_id: str,
    executable: Path,
    *,
    process_runner: McpProcessRunner = run_bounded_process,
    timeout: float = 15.0,
    max_output_bytes: int = 1024 * 1024,
) -> None:
    """Validate one local MCP server without retaining its live tool catalog."""

    if connector_id == "cua-driver":
        argv = [str(executable), "mcp"]
    elif connector_id == "headroom":
        argv = [str(executable), "mcp", "serve"]
    else:
        raise ValueError("Unsupported local MCP connector")
    for attempt in range(_MAX_VALIDATION_ATTEMPTS):
        try:
            result = process_runner(
                argv,
                env=_connector_process_env(connector_id),
                timeout=timeout,
                max_output_bytes=max_output_bytes,
                input_text=_mcp_requests(connector_id),
            )
        except subprocess.TimeoutExpired as exc:
            raise ManagedMcpValidationError(
                "The Claude Desktop connector MCP validation timed out."
            ) from exc
        except OutputLimitExceeded as exc:
            raise ManagedMcpValidationError(
                "The Claude Desktop connector MCP validation exceeded its output limit."
            ) from exc
        except OSError as exc:
            raise ManagedMcpValidationError(
                "The Claude Desktop connector MCP validation could not start."
            ) from exc
        except Exception as exc:
            raise ManagedMcpValidationError(
                "The Claude Desktop connector MCP validation failed."
            ) from exc
        if result.returncode != 0:
            raise ManagedMcpValidationError(
                "The Claude Desktop connector MCP validation failed."
            )
        try:
            _validated_mcp_responses(result.stdout)
        except ManagedMcpValidationError:
            if attempt == _MAX_VALIDATION_ATTEMPTS - 1:
                raise
        else:
            return
