"""Shared static catalog for Claude connectors and token optimizers."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Literal


class ConnectorKind(StrEnum):
    """Capability category exposed by a connector or optimizer."""

    REMOTE_OAUTH = "remote_oauth"
    LOCAL_MCP = "local_mcp"
    COMMAND_OPTIMIZER = "command_optimizer"


class ConnectorTransport(StrEnum):
    """Transport used to reach a connector."""

    HTTP = "http"
    STDIO = "stdio"
    NONE = "none"


class ConnectorTarget(StrEnum):
    """Client target where a connector can be configured."""

    CLAUDE_DESKTOP_3P = "claude_desktop_3p"
    CLAUDE_CODE = "claude_code"


class ConnectorDefaultPolicy(StrEnum):
    """Initial activation policy for a new target."""

    ENABLED_BY_DEFAULT = "enabled_by_default"
    OPT_IN = "opt_in"
    RECOMMENDED_OPT_IN = "recommended_opt_in"


class ConnectorProvisioningOwner(StrEnum):
    """Owner of the connector provisioning lifecycle."""

    MODELGLOT = "modelglot"
    VENDOR = "vendor"


OptimizerTool = Literal["cua_driver", "headroom", "rtk"]


@dataclass(frozen=True, slots=True)
class ConnectorDefinition:
    """Static presentation and capability metadata for one catalog entry."""

    connector_id: str
    display_name: str
    kind: ConnectorKind
    transport: ConnectorTransport
    supported_targets: tuple[ConnectorTarget, ...]
    default_policy: ConnectorDefaultPolicy
    icon_filename: str | None
    optimizer_tool: OptimizerTool | None
    provisioning_owner: ConnectorProvisioningOwner


CONNECTOR_CATALOG: Mapping[str, ConnectorDefinition] = MappingProxyType(
    {
        "composio": ConnectorDefinition(
            connector_id="composio",
            display_name="Composio",
            kind=ConnectorKind.REMOTE_OAUTH,
            transport=ConnectorTransport.HTTP,
            supported_targets=(ConnectorTarget.CLAUDE_DESKTOP_3P,),
            default_policy=ConnectorDefaultPolicy.ENABLED_BY_DEFAULT,
            icon_filename="composio.png",
            optimizer_tool=None,
            provisioning_owner=ConnectorProvisioningOwner.VENDOR,
        ),
        "microsoft365": ConnectorDefinition(
            connector_id="microsoft365",
            display_name="Microsoft 365",
            kind=ConnectorKind.REMOTE_OAUTH,
            transport=ConnectorTransport.HTTP,
            supported_targets=(ConnectorTarget.CLAUDE_DESKTOP_3P,),
            default_policy=ConnectorDefaultPolicy.OPT_IN,
            icon_filename="microsoft-365.png",
            optimizer_tool=None,
            provisioning_owner=ConnectorProvisioningOwner.VENDOR,
        ),
        "cua-driver": ConnectorDefinition(
            connector_id="cua-driver",
            display_name="Cua Driver",
            kind=ConnectorKind.LOCAL_MCP,
            transport=ConnectorTransport.STDIO,
            supported_targets=(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorTarget.CLAUDE_CODE,
            ),
            default_policy=ConnectorDefaultPolicy.RECOMMENDED_OPT_IN,
            icon_filename="cua-driver.png",
            optimizer_tool="cua_driver",
            provisioning_owner=ConnectorProvisioningOwner.MODELGLOT,
        ),
        "headroom": ConnectorDefinition(
            connector_id="headroom",
            display_name="Headroom",
            kind=ConnectorKind.LOCAL_MCP,
            transport=ConnectorTransport.STDIO,
            supported_targets=(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorTarget.CLAUDE_CODE,
            ),
            default_policy=ConnectorDefaultPolicy.RECOMMENDED_OPT_IN,
            icon_filename="headroom.png",
            optimizer_tool="headroom",
            provisioning_owner=ConnectorProvisioningOwner.MODELGLOT,
        ),
        "rtk": ConnectorDefinition(
            connector_id="rtk",
            display_name="RTK",
            kind=ConnectorKind.COMMAND_OPTIMIZER,
            transport=ConnectorTransport.NONE,
            supported_targets=(ConnectorTarget.CLAUDE_CODE,),
            default_policy=ConnectorDefaultPolicy.OPT_IN,
            icon_filename=None,
            optimizer_tool="rtk",
            provisioning_owner=ConnectorProvisioningOwner.MODELGLOT,
        ),
    }
)
