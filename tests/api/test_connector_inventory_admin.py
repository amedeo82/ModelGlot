import re
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.applications import FastAPI
from fastapi.testclient import TestClient

from modelglot.config.connector_catalog import CONNECTOR_CATALOG
from modelglot.core.json_types import JsonObject, load_json_value
from modelglot.core.version import package_version
from tests.api.support import create_test_app, runtime_for_app
from tests.wire_payload import object_array, object_payload, response_object


def _local_client(app: FastAPI) -> TestClient:
    return TestClient(
        app,
        base_url="http://127.0.0.1",
        client=("127.0.0.1", 50000),
    )


def _connector(
    connector_id: str,
    *,
    state: str = "available",
    configuration: str = "not_configured",
    ownership: str = "external",
    icon: str | None = None,
    description: str = "Safe connector description.",
) -> JsonObject:
    availability = (
        "missing"
        if state == "missing"
        else "error"
        if state == "error"
        else "available"
    )
    return {
        "id": connector_id,
        "name": connector_id,
        "description": description,
        "kind": "local_mcp",
        "transport": "stdio",
        "default_policy": "recommended_opt_in",
        "icon": icon,
        "component": {
            "availability": "available",
            "ownership": ownership,
            "installed_version": "1.2.3",
            "supported_version": "1.2.3",
        },
        "targets": [
            {
                "target": "claude_code",
                "state": state,
                "availability": availability,
                "configuration": configuration,
                "ownership": ownership,
                "message": "Safe connector status.",
            }
        ],
    }


def _inventory() -> JsonObject:
    return {
        "generated_at": "2026-12-12T12:00:00Z",
        "connectors": [
            _connector(
                "cua-driver",
                state="configured",
                configuration="configured",
                ownership="modelglot",
                icon="cua-driver.png",
            ),
            _connector("headroom", state="missing", icon="headroom.png"),
            _connector("rtk", state="error", ownership="unknown", icon="rtk.png"),
        ],
    }


def test_connector_inventory_endpoint_is_loopback_and_uncached() -> None:
    app = create_test_app()
    runtime = runtime_for_app(app)
    payload = _inventory()
    method = AsyncMock(return_value=payload)

    with patch.object(runtime, "detect_connectors", method):
        remote = TestClient(app, client=("203.0.113.10", 50000))
        remote_response = remote.get("/admin/api/connectors")
        response = _local_client(app).get("/admin/api/connectors")

    assert remote_response.status_code == 403
    method.assert_awaited_once_with()
    assert response.status_code == 200
    assert response.json() == payload
    assert response.headers["cache-control"] == "no-store"


def test_connector_inventory_endpoint_sanitizes_runtime_failures() -> None:
    app = create_test_app()
    runtime = runtime_for_app(app)
    failure = RuntimeError("C:/private/connector stderr with credential-like detail")

    with patch.object(runtime, "detect_connectors", AsyncMock(side_effect=failure)):
        response = _local_client(app).get("/admin/api/connectors")

    assert response.status_code == 500
    assert response.json() == {"detail": "Connector inventory is unavailable."}
    assert response.headers["cache-control"] == "no-store"
    assert "private" not in response.text
    assert "RuntimeError" not in response.text


def test_connector_inventory_payload_has_no_executable_or_journal_fields() -> None:
    app = create_test_app()
    runtime = runtime_for_app(app)
    payload = _inventory()

    with patch.object(runtime, "detect_connectors", AsyncMock(return_value=payload)):
        response = _local_client(app).get("/admin/api/connectors")

    body = response_object(response)
    assert set(body) == {"generated_at", "connectors"}
    for connector in object_array(body["connectors"]):
        connector_payload = object_payload(connector)
        assert set(connector_payload) == {
            "id",
            "name",
            "description",
            "kind",
            "transport",
            "default_policy",
            "icon",
            "component",
            "targets",
        }
        assert set(object_payload(connector_payload["component"])) == {
            "availability",
            "ownership",
            "installed_version",
            "supported_version",
        }
        for target in object_array(connector_payload["targets"]):
            assert set(object_payload(target)) == {
                "target",
                "state",
                "availability",
                "configuration",
                "ownership",
                "message",
            }
    serialized = response.text.lower()
    for forbidden in ("command", "executable", "environment", "journal", "path"):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    "filename",
    (
        "composio.png",
        "microsoft-365.png",
        "cua-driver.png",
        "headroom.png",
        "rtk.png",
    ),
)
def test_connector_icons_are_served_from_the_exact_packaged_allowlist(
    filename: str,
) -> None:
    asset_path = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "modelglot"
        / "assets"
        / "connectors"
        / filename
    )
    response = _local_client(create_test_app()).get(
        f"/admin/assets/{package_version()}/connectors/{filename}"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content == asset_path.read_bytes()
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "filename",
    (
        "connectors/unknown.png",
        "connectors/../connector-icon.png",
        "connectors%2F..%2Fconnector-icon.png",
    ),
)
def test_connector_icon_traversal_and_unknown_names_are_rejected(filename: str) -> None:
    response = _local_client(create_test_app()).get(
        f"/admin/assets/{package_version()}/{filename}"
    )

    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"


def test_connector_icons_are_loopback_only() -> None:
    response = TestClient(
        create_test_app(),
        base_url="http://127.0.0.1",
        client=("203.0.113.10", 50000),
    ).get(f"/admin/assets/{package_version()}/connectors/composio.png")

    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"


def test_connector_inventory_page_is_loopback_only() -> None:
    app = create_test_app()

    assert _local_client(app).get("/admin/connectors").status_code == 200
    remote = TestClient(app, client=("203.0.113.10", 50000))
    assert remote.get("/admin/connectors").status_code == 403


def test_admin_page_embeds_the_shared_connector_catalog() -> None:
    response = _local_client(create_test_app()).get("/admin")

    assert response.status_code == 200
    assert "__MODELGLOT_CONNECTOR_CATALOG__" not in response.text
    match = re.search(
        r'<script type="application/json" id="modelglotConnectorCatalog">'
        r"(.*?)</script>",
        response.text,
        re.DOTALL,
    )
    assert match is not None
    payload = object_payload(load_json_value(match.group(1).replace("<\\/", "</")))
    entries = {
        str(object_payload(entry)["id"]): object_payload(entry)
        for entry in object_array(payload["connectors"])
    }

    assert set(entries) == set(CONNECTOR_CATALOG)
    for connector_id, definition in CONNECTOR_CATALOG.items():
        entry = entries[connector_id]
        assert entry["name"] == definition.display_name
        assert entry["description"] == definition.description
        assert entry["kind"] == definition.kind.value
        assert entry["icon"] == definition.icon_filename


def test_admin_page_binds_connector_surfaces_to_the_catalog() -> None:
    response = _local_client(create_test_app()).get("/admin")

    assert response.status_code == 200
    assert (
        'data-connector-catalog-list="composio,microsoft365,cua-driver,headroom"'
        in response.text
    )
    assert 'data-connector-catalog-list="rtk,headroom"' in response.text
    assert 'data-connector-catalog-description="composio"' in response.text
    assert 'data-connector-catalog-description="cua-driver"' in response.text
    assert 'data-connector-catalog-description="headroom"' in response.text
    assert 'data-connector-catalog-description="microsoft365"' in response.text
    assert "What these connectors provide" in response.text


def test_connector_catalog_asset_is_served_from_the_allowlist() -> None:
    response = _local_client(create_test_app()).get(
        f"/admin/assets/{package_version()}/connector_catalog.js"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/javascript")
    assert "modelglotConnectorCatalog" in response.text
