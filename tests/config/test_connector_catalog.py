from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from modelglot.cli.optimizers import TOOLS
from modelglot.config.connector_catalog import (
    CONNECTOR_CATALOG,
    ConnectorDefaultPolicy,
    ConnectorDefinition,
    ConnectorKind,
    ConnectorProvisioningOwner,
    ConnectorTarget,
    ConnectorTransport,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONNECTOR_ASSETS = _REPO_ROOT / "src" / "modelglot" / "assets" / "connectors"


def test_catalog_entries_are_immutable_and_have_unique_ids_and_names() -> None:
    connector_ids = [
        definition.connector_id for definition in CONNECTOR_CATALOG.values()
    ]
    display_names = [
        definition.display_name for definition in CONNECTOR_CATALOG.values()
    ]

    assert len(connector_ids) == len(set(connector_ids))
    assert len(display_names) == len(set(display_names))
    assert set(CONNECTOR_CATALOG) == set(connector_ids)
    assert all(
        isinstance(definition, ConnectorDefinition)
        for definition in CONNECTOR_CATALOG.values()
    )

    definition = CONNECTOR_CATALOG["composio"]
    assert not hasattr(definition, "__dict__")
    with pytest.raises(FrozenInstanceError):
        definition.__setattr__("display_name", "Changed")


def test_catalog_contains_the_known_connector_and_optimizer_entries() -> None:
    assert set(CONNECTOR_CATALOG) == {
        "composio",
        "microsoft365",
        "cua-driver",
        "headroom",
        "rtk",
    }

    composio = CONNECTOR_CATALOG["composio"]
    microsoft365 = CONNECTOR_CATALOG["microsoft365"]
    cua_driver = CONNECTOR_CATALOG["cua-driver"]
    headroom = CONNECTOR_CATALOG["headroom"]
    rtk = CONNECTOR_CATALOG["rtk"]

    assert composio.kind is ConnectorKind.REMOTE_OAUTH
    assert composio.transport is ConnectorTransport.HTTP
    assert composio.default_policy is ConnectorDefaultPolicy.ENABLED_BY_DEFAULT
    assert microsoft365.kind is ConnectorKind.REMOTE_OAUTH
    assert microsoft365.default_policy is ConnectorDefaultPolicy.OPT_IN
    assert cua_driver.kind is ConnectorKind.LOCAL_MCP
    assert headroom.kind is ConnectorKind.LOCAL_MCP
    assert rtk.kind is ConnectorKind.COMMAND_OPTIMIZER


def test_supported_targets_are_valid_and_explicit() -> None:
    valid_targets = set(ConnectorTarget)

    for definition in CONNECTOR_CATALOG.values():
        assert definition.supported_targets
        assert set(definition.supported_targets) <= valid_targets
        assert len(definition.supported_targets) == len(
            set(definition.supported_targets)
        )

    assert CONNECTOR_CATALOG["composio"].supported_targets == (
        ConnectorTarget.CLAUDE_DESKTOP_3P,
    )
    assert CONNECTOR_CATALOG["microsoft365"].supported_targets == (
        ConnectorTarget.CLAUDE_DESKTOP_3P,
    )
    assert CONNECTOR_CATALOG["cua-driver"].supported_targets == (
        ConnectorTarget.CLAUDE_DESKTOP_3P,
        ConnectorTarget.CLAUDE_CODE,
    )
    assert CONNECTOR_CATALOG["headroom"].supported_targets == (
        ConnectorTarget.CLAUDE_DESKTOP_3P,
        ConnectorTarget.CLAUDE_CODE,
    )


def test_icons_are_existing_local_png_assets() -> None:
    for definition in CONNECTOR_CATALOG.values():
        if definition.icon_filename is None:
            continue
        assert Path(definition.icon_filename).name == definition.icon_filename
        icon_path = _CONNECTOR_ASSETS / definition.icon_filename
        assert icon_path.is_file()
        assert icon_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_rtk_is_not_an_mcp_connector() -> None:
    rtk = CONNECTOR_CATALOG["rtk"]

    assert rtk.kind is ConnectorKind.COMMAND_OPTIMIZER
    assert rtk.transport is ConnectorTransport.NONE
    assert rtk.supported_targets == (ConnectorTarget.CLAUDE_CODE,)
    assert rtk.icon_filename == "rtk.png"


def test_every_catalog_entry_has_a_non_empty_description() -> None:
    for definition in CONNECTOR_CATALOG.values():
        description = definition.description
        assert description
        assert description.strip() == description
        assert description.endswith(".")
        assert len(description) <= 512
        assert "/" not in description
        assert "\\" not in description

    rtk = CONNECTOR_CATALOG["rtk"]
    assert "not an MCP connector" in rtk.description
    headroom = CONNECTOR_CATALOG["headroom"]
    assert "never proxies" in headroom.description
    composio = CONNECTOR_CATALOG["composio"]
    assert "remote Workbench and Bash tools blocked" in composio.description
    cua_driver = CONNECTOR_CATALOG["cua-driver"]
    assert (
        "reviewed read-only maintenance and state tools do not"
        in cua_driver.description
    )


def test_local_connectors_are_recommended_but_opt_in() -> None:
    for connector_id in ("cua-driver", "headroom"):
        definition = CONNECTOR_CATALOG[connector_id]
        assert definition.kind is ConnectorKind.LOCAL_MCP
        assert definition.default_policy is ConnectorDefaultPolicy.RECOMMENDED_OPT_IN


def test_catalog_does_not_accept_arbitrary_commands_or_paths() -> None:
    forbidden_fields = {"command", "executable", "args", "env", "path", "profile_path"}

    assert forbidden_fields.isdisjoint(ConnectorDefinition.__slots__)
    for definition in CONNECTOR_CATALOG.values():
        assert not any(
            isinstance(value, str) and ("/" in value or "\\" in value)
            for value in (
                definition.connector_id,
                definition.display_name,
                definition.icon_filename,
                definition.optimizer_tool,
            )
            if value is not None
        )


def test_associated_optimizer_tools_match_the_existing_component_manifest() -> None:
    associated_tools = {
        definition.optimizer_tool
        for definition in CONNECTOR_CATALOG.values()
        if definition.optimizer_tool is not None
    }

    assert associated_tools <= set(TOOLS)
    assert CONNECTOR_CATALOG["composio"].optimizer_tool is None
    assert CONNECTOR_CATALOG["microsoft365"].optimizer_tool is None
    assert CONNECTOR_CATALOG["cua-driver"].optimizer_tool == "cua_driver"
    assert CONNECTOR_CATALOG["headroom"].optimizer_tool == "headroom"
    assert CONNECTOR_CATALOG["rtk"].optimizer_tool == "rtk"


def test_provisioning_ownership_is_explicit() -> None:
    assert (
        CONNECTOR_CATALOG["composio"].provisioning_owner
        is ConnectorProvisioningOwner.VENDOR
    )
    assert (
        CONNECTOR_CATALOG["microsoft365"].provisioning_owner
        is ConnectorProvisioningOwner.VENDOR
    )
    assert (
        CONNECTOR_CATALOG["cua-driver"].provisioning_owner
        is ConnectorProvisioningOwner.MODELGLOT
    )
    assert (
        CONNECTOR_CATALOG["headroom"].provisioning_owner
        is ConnectorProvisioningOwner.MODELGLOT
    )
    assert (
        CONNECTOR_CATALOG["rtk"].provisioning_owner
        is ConnectorProvisioningOwner.MODELGLOT
    )
