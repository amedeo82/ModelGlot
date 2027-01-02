"""Pure public models for connector detection results."""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from modelglot.config.connector_catalog import (
    CONNECTOR_CATALOG,
    ConnectorDefaultPolicy,
    ConnectorKind,
    ConnectorTarget,
    ConnectorTransport,
)
from modelglot.core.json_types import JsonObject


class ConnectorAvailability(StrEnum):
    """Whether the component required by a connector is installed."""

    NOT_INSTALLED = "not_installed"
    AVAILABLE = "available"
    MISSING = "missing"
    ERROR = "error"


class ConnectorConfiguration(StrEnum):
    """How a connector is configured on one target."""

    NOT_CONFIGURED = "not_configured"
    CONFIGURED = "configured"
    DISABLED = "disabled"
    DRIFTED = "drifted"
    ERROR = "error"


class ConnectorOwnership(StrEnum):
    """Who owns the installed component or target configuration."""

    MODELGLOT = "modelglot"
    EXTERNAL = "external"
    VENDOR = "vendor"
    UNKNOWN = "unknown"


class ConnectorState(StrEnum):
    """Public state shown for a connector or one of its targets."""

    NOT_INSTALLED = "not_installed"
    AVAILABLE = "available"
    CONFIGURED = "configured"
    MISSING = "missing"
    DISABLED = "disabled"
    DRIFTED = "drifted"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class ConnectorComponentStatus:
    """Safe component availability and ownership metadata."""

    availability: ConnectorAvailability
    ownership: ConnectorOwnership
    installed_version: str | None
    supported_version: str | None


@dataclass(frozen=True, slots=True)
class ConnectorTargetStatus:
    """Safe state of one connector on one supported target."""

    target: ConnectorTarget
    state: ConnectorState
    availability: ConnectorAvailability
    configuration: ConnectorConfiguration
    ownership: ConnectorOwnership
    message: str


@dataclass(frozen=True, slots=True)
class ConnectorStatus:
    """Aggregated safe status for one catalog connector."""

    connector_id: str
    display_name: str
    description: str
    kind: ConnectorKind
    transport: ConnectorTransport
    default_policy: ConnectorDefaultPolicy
    icon_filename: str | None
    component: ConnectorComponentStatus
    targets: tuple[ConnectorTargetStatus, ...]


@dataclass(frozen=True, slots=True)
class ConnectorInventory:
    """Cached read model containing every catalog connector."""

    generated_at: datetime
    connectors: tuple[ConnectorStatus, ...]


def connector_catalog_payload() -> JsonObject:
    """Serialize the static catalog for Admin surfaces that render descriptions."""

    return {
        "connectors": [
            {
                "id": definition.connector_id,
                "name": definition.display_name,
                "description": definition.description,
                "kind": definition.kind.value,
                "icon": definition.icon_filename,
            }
            for definition in CONNECTOR_CATALOG.values()
        ]
    }


def connector_inventory_payload(inventory: ConnectorInventory) -> JsonObject:
    """Serialize a connector inventory without paths, commands, or secrets."""

    generated_at = (
        inventory.generated_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    )
    connectors: list[JsonObject] = []
    for connector in inventory.connectors:
        targets: list[JsonObject] = [
            {
                "target": target.target.value,
                "state": target.state.value,
                "availability": target.availability.value,
                "configuration": target.configuration.value,
                "ownership": target.ownership.value,
                "message": target.message,
            }
            for target in connector.targets
        ]
        connectors.append(
            {
                "id": connector.connector_id,
                "name": connector.display_name,
                "description": connector.description,
                "kind": connector.kind.value,
                "transport": connector.transport.value,
                "default_policy": connector.default_policy.value,
                "icon": connector.icon_filename,
                "component": {
                    "availability": connector.component.availability.value,
                    "ownership": connector.component.ownership.value,
                    "installed_version": connector.component.installed_version,
                    "supported_version": connector.component.supported_version,
                },
                "targets": targets,
            }
        )
    return {"generated_at": generated_at, "connectors": connectors}
