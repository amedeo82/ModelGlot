"""Runtime resolution for local connector component executables."""

from collections.abc import Callable
from pathlib import Path

from modelglot.cli.optimizers import OptimizerError, OptimizerManager
from modelglot.config.connector_catalog import CONNECTOR_CATALOG
from modelglot.core.json_types import JsonObject
from modelglot.harnesses.claude_desktop_integration import ManagedMcpExecutableError

_OptimizerStatusReader = Callable[[], JsonObject]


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
