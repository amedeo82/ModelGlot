import json
from pathlib import Path
from typing import cast

import pytest
from playwright.sync_api import Page, Route, expect

from modelglot.config.connector_catalog import CONNECTOR_CATALOG
from modelglot.core.json_types import JsonObject
from modelglot.harnesses import claude_desktop_integration as desktop
from tests.wire_payload import (
    array_payload,
    decode_object,
    object_payload,
    response_object,
)


@pytest.mark.parametrize("status_failure", ["none", "read", "startup"])
def test_real_disconnect_failure_keeps_retry_after_reload(
    page: Page,
    admin_base_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status_failure: str,
):
    profile = tmp_path / "Claude-3p/configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    page.goto(admin_base_url + "/admin/integrations")
    opener = page.locator("#openClaudeDesktopIntegration")
    expect(opener).to_have_text("Connect")
    opener.click()
    dialog = page.locator("#claudeDesktopIntegrationDialog")
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(opener).to_have_text("Disconnect")
    unlink = Path.unlink

    def fail(path: Path, missing_ok: bool = False):
        if path == profile:
            raise PermissionError("test")
        return unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", fail)
        opener.click()
        endpoint = "**/admin/api/integrations/claude-desktop"
        if status_failure == "read":
            page.route(
                endpoint,
                lambda route: route.fulfill(
                    status=503, json={"detail": "Status unavailable"}
                ),
            )
        elif status_failure == "startup":
            marker = tmp_path / ".modelglot/claude-desktop-disconnect.json"
            failed = {"state": "failed", "message": "Startup check failed"}

            def failed_update(route: Route):
                result = route.fetch()
                body = response_object(result)
                if marker.exists():
                    body["connected"] = None
                    body["update"] = failed
                route.fulfill(response=result, json=body)

            def failed_startup(route: Route):
                result = route.fetch()
                body = response_object(result)
                if marker.exists():
                    object_payload(object_payload(body["startup"])["integrations"])[
                        "claude-desktop"
                    ] = failed
                route.fulfill(response=result, json=body)

            page.route(endpoint, failed_update)
            page.route("**/admin/api/status", failed_startup)
        dialog.get_by_role("button", name="Disconnect", exact=True).click()
        expect(
            dialog.get_by_role(
                "button",
                name="Disconnect" if status_failure == "read" else "Retry disconnect",
                exact=True,
            )
        ).to_be_enabled()
        expect(dialog.get_by_role("alert")).to_be_visible()
        assert profile.exists()
        if status_failure == "read":
            page.unroute(endpoint)
        page.reload()
        expect(opener).to_have_text("Retry disconnect")
        expect(opener).to_be_enabled()
    opener.click()
    dialog.get_by_role("button", name="Retry disconnect", exact=True).click()
    expect(dialog).not_to_be_visible()
    expect(opener).to_have_text("Connect")
    assert not profile.exists()
    assert not (tmp_path / ".modelglot/claude-desktop-disconnect.json").exists()


def test_desktop_connect_disconnect_and_retry(
    page: Page, admin_base_url: str, tmp_path: Path
):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(admin_base_url + "/admin/integrations")
    opener = page.locator("#openClaudeDesktopIntegration")
    expect(opener).to_have_text("Connect")
    expect(opener).to_be_enabled()
    dialog = page.locator("#claudeDesktopIntegrationDialog")
    profile = tmp_path / "Claude-3p/configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    for dismissal in ("close", "escape", "outside"):
        opener.click()
        expect(dialog).to_be_visible()
        expect(dialog.locator("#claudeDesktopIntegrationFiles")).to_contain_text(
            str(profile.resolve())
        )
        dialog.locator("p").first.click()
        expect(dialog).to_be_visible()
        if dismissal == "close":
            dialog.get_by_role("button", name="Close", exact=True).click()
        elif dismissal == "escape":
            page.keyboard.press("Escape")
        else:
            page.mouse.click(1, 1)
        expect(dialog).not_to_be_visible()
        expect(opener).to_be_focused()
    assert not profile.exists()
    opener.click()
    page.screenshot(path=str(tmp_path / "claude-desktop-connect.png"))
    action = dialog.get_by_role("button", name="Connect", exact=True)
    action.click()
    expect(dialog).not_to_be_visible()
    expect(opener).to_have_text("Disconnect")
    expect(opener).to_have_css("color", "rgb(239, 68, 68)")
    assert json.loads(profile.read_text())["inferenceProvider"] == "gateway"
    page.reload()
    expect(opener).to_have_text("Disconnect")
    page.screenshot(path=str(tmp_path / "claude-desktop-connected.png"))
    opener.click()
    endpoint = "**/admin/api/integrations/claude-desktop/disconnect"
    page.route(
        endpoint,
        lambda route: route.fulfill(
            status=503, json={"detail": "File is busy; retry."}
        ),
    )
    dialog.get_by_role("button", name="Disconnect", exact=True).click()
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("alert")).to_contain_text("retry")
    expect(dialog.get_by_role("button", name="Disconnect", exact=True)).to_be_enabled()
    page.unroute(endpoint)
    dialog.get_by_role("button", name="Disconnect", exact=True).click()
    expect(dialog).not_to_be_visible()
    expect(opener).to_have_text("Connect")
    assert not profile.exists()
    assert (
        json.loads((tmp_path / "Claude-3p/claude_desktop_config.json").read_text())[
            "deploymentMode"
        ]
        == "1p"
    )
    assert not (tmp_path / "vscode/settings.json").exists()
    expect(page.locator("#dirtyState")).to_have_text("No changes")


@pytest.mark.parametrize(
    ("connector_id", "checkbox_id"),
    [
        ("cua_driver", "claudeDesktopCuaDriverEnabled"),
        ("headroom", "claudeDesktopHeadroomEnabled"),
    ],
)
def test_desktop_local_connector_can_be_saved_refreshed_and_disabled(
    page: Page,
    admin_base_url: str,
    connector_id: str,
    checkbox_id: str,
):
    page.goto(admin_base_url + "/admin/integrations")
    opener = page.locator("#openClaudeDesktopIntegration")
    opener.click()
    dialog = page.locator("#claudeDesktopIntegrationDialog")
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(opener).to_have_text("Disconnect")

    enabled = False
    requests: list[JsonObject] = []
    refresh_requests: list[JsonObject] = []
    status_enabled: list[bool] = []

    def save_route(route: Route) -> None:
        nonlocal enabled
        payload = cast(JsonObject, json.loads(route.request.post_data or "{}"))
        requests.append(payload)
        enabled = bool(object_payload(payload[connector_id])["enabled"])
        route.fulfill(
            status=200,
            json={
                "connected": True,
                "connectors": {
                    "composio": {"enabled": True},
                    "microsoft_365": {"mode": "disabled"},
                    "cua_driver": {
                        "enabled": connector_id == "cua_driver" and enabled,
                        "state": "configured",
                    },
                    "headroom": {
                        "enabled": connector_id == "headroom" and enabled,
                        "state": "configured",
                    },
                    "configuration_error": False,
                },
            },
        )

    def status_route(route: Route) -> None:
        status_enabled.append(enabled)
        route.fulfill(
            status=200,
            json={
                "connected": True,
                "disconnect_pending": False,
                "connectors": {
                    "composio": {"enabled": True},
                    "microsoft_365": {"mode": "disabled"},
                    "cua_driver": {
                        "enabled": connector_id == "cua_driver" and enabled,
                        "state": "configured",
                    },
                    "headroom": {
                        "enabled": connector_id == "headroom" and enabled,
                        "state": "configured",
                    },
                    "configuration_error": False,
                },
                "paths": {},
                "update": {"state": "ready", "changed": False, "message": None},
            },
        )

    def refresh_route(route: Route) -> None:
        refresh_requests.append({})
        route.fulfill(
            status=200,
            json={"update": {"state": "starting", "changed": False, "message": None}},
        )

    page.route("**/admin/api/integrations/claude-desktop/connectors", save_route)
    page.route("**/admin/api/integrations/claude-desktop/refresh", refresh_route)
    page.route("**/admin/api/integrations/claude-desktop", status_route)

    opener.click()
    checkbox = dialog.locator(f"#{checkbox_id}")
    expect(checkbox).not_to_be_checked()
    checkbox.check()
    dialog.get_by_role("button", name="Save connectors", exact=True).click()
    expect(dialog.locator("#claudeDesktopConnectorMessage")).to_contain_text(
        "Connector settings saved"
    )
    assert object_payload(requests[-1][connector_id])["enabled"] is True
    other_connector_id = "headroom" if connector_id == "cua_driver" else "cua_driver"
    assert other_connector_id not in requests[-1]
    assert "composio" not in requests[-1]
    assert "microsoft_365" not in requests[-1]
    dialog.get_by_role("button", name="Refresh connectors", exact=True).click()
    expect(dialog.locator("#claudeDesktopConnectorMessage")).to_contain_text(
        "Connector refresh started"
    )
    assert len(refresh_requests) == 1

    page.reload()
    page.wait_for_timeout(500)
    assert status_enabled and status_enabled[-1] is True
    opener.click()
    expect(dialog.locator(f"#{checkbox_id}")).to_be_checked()
    dialog.locator(f"#{checkbox_id}").uncheck()
    dialog.get_by_role("button", name="Save connectors", exact=True).click()
    expect(dialog.locator("#claudeDesktopConnectorMessage")).to_contain_text(
        "Connector settings saved"
    )
    assert object_payload(requests[-1][connector_id])["enabled"] is False
    assert "composio" not in requests[-1]
    assert "microsoft_365" not in requests[-1]

    page.reload()
    opener.click()
    expect(dialog.locator(f"#{checkbox_id}")).not_to_be_checked()


def test_desktop_connector_configuration_lifecycle(
    page: Page, admin_base_url: str, tmp_path: Path
):
    page.goto(admin_base_url + "/admin/integrations")
    opener = page.locator("#openClaudeDesktopIntegration")
    opener.click()
    dialog = page.locator("#claudeDesktopIntegrationDialog")
    connectors = dialog.locator("#claudeDesktopConnectors")
    composio = dialog.locator("#claudeDesktopComposioEnabled")
    mode = dialog.locator("#claudeDesktopMicrosoftMode")
    save = dialog.get_by_role("button", name="Save connectors", exact=True)
    expect(connectors).to_be_visible()
    title_spacing: list[int] = page.evaluate(
        """() => {
          const dialog = document.getElementById("claudeDesktopIntegrationDialog");
          const connectors = document.getElementById("claudeDesktopConnectors");
          const distance = (heading, text) => Math.round(
            text.getBoundingClientRect().top - heading.getBoundingClientRect().bottom
          );
          return [
            distance(
              dialog.querySelector(":scope > .section-heading"),
              document.getElementById("claudeDesktopIntegrationDescription")
            ),
            distance(
              connectors.querySelector(":scope > .section-heading"),
              connectors.querySelector(":scope > p")
            ),
          ];
        }"""
    )
    assert title_spacing == [24, 24]
    guide = dialog.locator("#claudeDesktopConnectorGuide")
    expect(guide).to_be_visible()
    guide.locator("summary").click()
    expect(guide).to_have_js_property("open", True)
    expect(guide).to_contain_text(CONNECTOR_CATALOG["composio"].description)
    expect(guide).to_contain_text(CONNECTOR_CATALOG["microsoft365"].description)
    expect(guide).to_contain_text(CONNECTOR_CATALOG["cua-driver"].description)
    expect(guide).to_contain_text(CONNECTOR_CATALOG["headroom"].description)
    for connector_id in ("composio", "cua-driver", "headroom", "microsoft365"):
        expect(
            dialog.locator(f'[data-connector-catalog-description="{connector_id}"]')
        ).to_have_text(CONNECTOR_CATALOG[connector_id].description)
    expect(composio).to_be_checked()
    expect(mode).to_have_value("disabled")
    expect(dialog.locator("#claudeDesktopMicrosoftIds")).to_have_count(0)
    expect(dialog.locator("#claudeDesktopMicrosoftTenantId")).to_have_count(0)
    expect(dialog.locator("#claudeDesktopMicrosoftClientId")).to_have_count(0)
    expect(save).to_be_hidden()

    mode.select_option("remote")
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(opener).to_have_text("Disconnect")

    profile = tmp_path / "Claude-3p/configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert [object_payload(entry)["name"] for entry in entries] == [
        "ModelGlot Composio",
        "ModelGlot Microsoft 365 Remote",
    ]
    assert object_payload(entries[1]) == {
        "name": "ModelGlot Microsoft 365 Remote",
        "url": "https://microsoft365.mcp.claude.com/mcp",
        "transport": "http",
        "oauth": True,
    }

    page.reload()
    opener.click()
    expect(composio).to_be_checked()
    expect(mode).to_have_value("remote")
    expect(save).to_be_visible()

    mode.select_option("disabled")
    guard: dict[str, object] = page.evaluate(
        """() => {
          document.getElementById("saveClaudeDesktopConnectors").click();
          return {
            busy: claudeDesktopIntegration.busy,
            check: beginIntegrationCheck(claudeDesktopIntegration),
          };
        }"""
    )
    assert guard == {"busy": True, "check": None}
    expect(dialog.locator("#claudeDesktopConnectorMessage")).to_contain_text(
        "Connector settings saved"
    )
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert [object_payload(entry)["name"] for entry in entries] == [
        "ModelGlot Composio"
    ]

    endpoint = "**/admin/api/integrations/claude-desktop/connectors"
    page.route(
        endpoint,
        lambda route: route.fulfill(
            status=503, json={"detail": "Connector file is busy; retry."}
        ),
    )
    composio.uncheck()
    save.click()
    expect(dialog).to_be_visible()
    expect(dialog.get_by_role("alert")).to_contain_text("retry")
    expect(composio).not_to_be_checked()
    page.unroute(endpoint)

    mode.select_option("disabled")
    save.click()
    expect(dialog.locator("#claudeDesktopConnectorMessage")).to_contain_text(
        "Connector settings saved"
    )
    assert json.loads(profile.read_text())["managedMcpServers"] == []
    page.set_viewport_size({"width": 390, "height": 844})
    expect(dialog).to_be_visible()
    save.scroll_into_view_if_needed()
    expect(save).to_be_in_viewport()
    expect(page.locator("#dirtyState")).to_have_text("No changes")
