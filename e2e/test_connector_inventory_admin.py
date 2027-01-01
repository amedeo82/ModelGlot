from typing import Any

import pytest
from playwright.sync_api import Page, Route, expect

CONNECTOR_ENDPOINT = "**/admin/api/connectors"
CONNECTOR_PATH = "/admin/connectors"


def _target(
    target: str,
    state: str,
    configuration: str,
    ownership: str,
    message: str,
) -> dict[str, Any]:
    availability = (
        "missing"
        if state == "missing"
        else "error"
        if state == "error"
        else "available"
    )
    return {
        "target": target,
        "state": state,
        "availability": availability,
        "configuration": configuration,
        "ownership": ownership,
        "message": message,
    }


def _inventory() -> dict[str, Any]:
    return {
        "generated_at": "2026-12-12T12:00:00Z",
        "connectors": [
            {
                "id": "composio",
                "name": "Composio",
                "description": (
                    "One Composio cloud connection for Microsoft 365 and many"
                    " other SaaS toolkits, with tool discovery allowed and"
                    " execution approval-gated."
                ),
                "kind": "remote_oauth",
                "transport": "http",
                "default_policy": "enabled_by_default",
                "icon": "composio.png",
                "component": {
                    "availability": "available",
                    "ownership": "vendor",
                    "installed_version": None,
                    "supported_version": None,
                },
                "targets": [
                    _target(
                        "claude_desktop_3p",
                        "configured",
                        "configured",
                        "vendor",
                        "The connector is configured for Claude Desktop.",
                    )
                ],
            },
            {
                "id": "microsoft365",
                "name": "Microsoft 365",
                "description": (
                    "Direct access through the Anthropic-hosted Microsoft 365"
                    " MCP server with browser OAuth; an alternative to the"
                    " Composio Microsoft 365 toolkit."
                ),
                "kind": "remote_oauth",
                "transport": "http",
                "default_policy": "opt_in",
                "icon": "microsoft-365.png",
                "component": {
                    "availability": "available",
                    "ownership": "vendor",
                    "installed_version": None,
                    "supported_version": None,
                },
                "targets": [
                    _target(
                        "claude_desktop_3p",
                        "available",
                        "not_configured",
                        "vendor",
                        "The connector is available but is not configured.",
                    )
                ],
            },
            {
                "id": "cua-driver",
                "name": "Cua Driver",
                "description": (
                    "Local computer-use MCP tools discovered live by the"
                    " client; every call, including tools added by future"
                    " releases, stays approval-gated."
                ),
                "kind": "local_mcp",
                "transport": "stdio",
                "default_policy": "recommended_opt_in",
                "icon": "cua-driver.png",
                "component": {
                    "availability": "available",
                    "ownership": "modelglot",
                    "installed_version": "0.73.7",
                    "supported_version": "0.73.7",
                },
                "targets": [
                    _target(
                        "claude_desktop_3p",
                        "configured",
                        "configured",
                        "modelglot",
                        "The connector is configured for Claude Desktop.",
                    ),
                    _target(
                        "claude_code",
                        "available",
                        "not_configured",
                        "external",
                        "The connector is available for Claude Code.",
                    ),
                ],
                "command": "C:/private/cua-driver.exe",
            },
            {
                "id": "headroom",
                "name": "Headroom",
                "description": (
                    "Local on-demand MCP compression and retrieval that never"
                    " proxies or compresses ModelGlot model traffic."
                ),
                "kind": "local_mcp",
                "transport": "stdio",
                "default_policy": "recommended_opt_in",
                "icon": "headroom.png",
                "component": {
                    "availability": "missing",
                    "ownership": "external",
                    "installed_version": "0.46.0",
                    "supported_version": "0.46.0",
                },
                "targets": [
                    _target(
                        "claude_code",
                        "missing",
                        "not_configured",
                        "unknown",
                        "The connector component is missing.",
                    )
                ],
            },
            {
                "id": "rtk",
                "name": "RTK",
                "description": (
                    "Command optimizer that filters CLI output such as Git,"
                    " test, and log noise before it reaches the model; it is"
                    " not an MCP connector."
                ),
                "kind": "command_optimizer",
                "transport": "none",
                "default_policy": "opt_in",
                "icon": "rtk.png",
                "component": {
                    "availability": "error",
                    "ownership": "unknown",
                    "installed_version": None,
                    "supported_version": "1.2.1",
                },
                "targets": [
                    _target(
                        "claude_code",
                        "error",
                        "error",
                        "unknown",
                        "The component status could not be read.",
                    )
                ],
                "journal": "C:/private/rtk-journal.json",
            },
        ],
    }


def _route_inventory(page: Page) -> None:
    def respond(route: Route) -> None:
        route.fulfill(json=_inventory())

    page.route(CONNECTOR_ENDPOINT, respond)


@pytest.mark.parametrize("width", (1280, 390))
def test_connector_inventory_shows_real_states_without_mutation_actions(
    page: Page, admin_base_url: str, width: int
) -> None:
    page.set_viewport_size({"width": width, "height": 900})
    _route_inventory(page)
    page.goto(f"{admin_base_url}{CONNECTOR_PATH}")

    expect(page.locator("#view-connectors")).to_be_visible()
    expect(page.locator("#connectorInventoryCards")).to_be_visible()
    expect(page.locator("#connectorInventoryGeneratedAt")).to_have_text(
        "2026-12-12T12:00:00Z"
    )
    expect(
        page.locator('[data-connector-group="connectors"] .connector-inventory-card')
    ).to_have_count(4)
    expect(
        page.locator(
            '[data-connector-group="token_optimization"] .connector-inventory-card'
        )
    ).to_have_count(1)

    cua = page.locator('[data-connector-card="cua-driver"]')
    expect(cua).to_be_visible()
    expect(cua).to_contain_text("Recommended")
    expect(cua).to_contain_text("Managed")
    expect(cua).to_contain_text("Configured")
    expect(cua.locator(".connector-inventory-icon")).to_be_visible()
    expect(cua).to_contain_text("Claude Desktop")
    expect(cua).to_contain_text("Claude Code CLI")

    headroom = page.locator('[data-connector-card="headroom"]')
    expect(headroom).to_contain_text("Missing")
    expect(headroom).to_contain_text("External")

    rtk = page.locator('[data-connector-card="rtk"]')
    expect(rtk).to_be_visible()
    expect(rtk).to_contain_text("Error")
    expect(rtk).to_contain_text("Command optimizer")
    expect(rtk.locator(".connector-inventory-icon")).to_be_visible()

    for connector_id in (
        "composio",
        "microsoft365",
        "cua-driver",
        "headroom",
        "rtk",
    ):
        card = page.locator(f'[data-connector-card="{connector_id}"]')
        expect(card.locator(".connector-inventory-description")).to_be_visible()

    buttons = page.locator("#view-connectors button").all_inner_texts()
    assert buttons == ["Refresh"]
    for action in ("Enable", "Update", "Adopt", "Remove"):
        expect(page.locator("#view-connectors button", has_text=action)).to_have_count(
            0
        )

    body = page.locator("#view-connectors").inner_text()
    assert "C:/private" not in body
    assert "cua-driver.exe" not in body
    assert "journal" not in body.lower()


def test_connector_inventory_rejects_malformed_payload_without_exposing_private_fields(
    page: Page, admin_base_url: str
) -> None:
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    payload = _inventory()
    payload["connectors"] = [
        {
            **payload["connectors"][0],
            "component": {
                **payload["connectors"][0]["component"],
                "availability": "C:/private/composio.json",
            },
        }
    ]

    page.route(CONNECTOR_ENDPOINT, lambda route: route.fulfill(json=payload))
    page.goto(f"{admin_base_url}{CONNECTOR_PATH}")

    expect(page.locator("#connectorInventoryError")).to_be_visible()
    expect(page.locator("#connectorInventoryError")).to_contain_text(
        "invalid connector inventory"
    )
    expect(page.locator("#connectorInventoryCards")).to_be_hidden()
    body = page.locator("#view-connectors").inner_text()
    assert "C:/private" not in body
    assert errors == []
