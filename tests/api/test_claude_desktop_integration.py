import json
from pathlib import Path
from typing import cast
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modelglot.application.errors import InvalidRequestError
from modelglot.application.routing import ModelRouter
from modelglot.config.settings import Settings
from modelglot.core.gateway_model_ids import desktop_model_id
from modelglot.harnesses import claude_desktop_integration as desktop
from tests.api.support import create_test_app, runtime_for_app
from tests.wire_payload import (
    array_payload,
    decode_object,
    object_payload,
    response_object,
    response_payload,
    string_payload,
)

ROOT = "/admin/api/integrations/claude-desktop"


def test_pending_disconnect_survives_runtime_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(host="127.0.0.1", port=4321, proxy_auth_token="original")
    root = desktop.config_root()
    profile = root / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    unlink = Path.unlink

    def fail(path: Path, missing_ok: bool = False):
        if path == profile:
            raise PermissionError("test")
        return unlink(path, missing_ok=missing_ok)

    with TestClient(
        create_test_app(settings),
        base_url="http://127.0.0.1",
        client=("127.0.0.1", 50000),
    ) as client:
        assert client.post(ROOT + "/connect").status_code == 200
        with monkeypatch.context() as patch:
            patch.setattr(Path, "unlink", fail)
            assert client.post(ROOT + "/disconnect").status_code == 503
        assert response_object(client.get(ROOT))["disconnect_pending"] is True
    before = profile.read_bytes()
    with TestClient(
        create_test_app(settings.model_copy(update={"proxy_auth_token": "rotated"})),
        base_url="http://127.0.0.1",
        client=("127.0.0.1", 50000),
    ) as client:
        status = response_object(client.get(ROOT))
        assert status["disconnect_pending"] is True
        assert profile.read_bytes() == before
        refused = client.post(ROOT + "/connect")
        assert refused.status_code == 400
        assert "Finish disconnecting" in string_payload(
            response_object(refused)["detail"]
        )
        result = response_object(client.post(ROOT + "/disconnect"))
        assert result["connected"] is False
        assert result["disconnect_pending"] is False
        assert not profile.exists()


@pytest.fixture
def client():
    app = create_test_app(
        Settings(host="0.0.0.0", port=4321, proxy_auth_token="desktop-secret")
    )
    with TestClient(
        app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)
    ) as client:
        yield client


def test_desktop_routes_connect_disconnect_and_hide_credentials(
    client: TestClient,
) -> None:
    root = desktop.config_root()
    response = client.get(ROOT)
    assert response_object(response)["connected"] is False
    assert response.headers["cache-control"] == "no-store"
    assert not root.exists()
    response = client.post(ROOT + "/connect")
    assert response.status_code == 200
    assert response_object(response)["connected"] is True
    assert "desktop-secret" not in response.text
    profile = root / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    assert (
        decode_object(profile.read_text())["inferenceGatewayBaseUrl"]
        == "http://127.0.0.1:4321"
    )
    config = decode_object(profile.read_text())
    models = [desktop_model_id("nvidia_nim/one")]
    config["inferenceModels"] = models
    profile.write_text(json.dumps(config))
    before = {path: path.stat().st_mtime_ns for path in root.rglob("*.json")}
    response = client.get(ROOT)
    assert response_object(response)["connected"] is True
    assert "desktop-secret" not in response.text
    assert decode_object(profile.read_text())["inferenceModels"] == models
    assert before == {path: path.stat().st_mtime_ns for path in root.rglob("*.json")}
    assert response_object(client.post(ROOT + "/disconnect"))["connected"] is False
    assert not profile.exists()


def test_desktop_connector_routes_round_trip_without_exposing_raw_entries(
    client: TestClient,
) -> None:
    assert response_object(client.get(ROOT))["connectors"] == {
        "composio": {"enabled": False},
        "microsoft_365": {"mode": "disabled"},
        "cua_driver": {"enabled": False, "state": "disabled"},
        "headroom": {"enabled": False, "state": "disabled"},
        "configuration_error": False,
    }
    disconnected = client.put(
        ROOT + "/connectors",
        json={"composio": {"enabled": True}, "microsoft_365": {"mode": "disabled"}},
    )
    assert disconnected.status_code == 400
    assert not desktop.config_root().exists()

    assert client.post(ROOT + "/connect").status_code == 200
    response = client.put(
        ROOT + "/connectors",
        json={
            "composio": {"enabled": True},
            "microsoft_365": {"mode": "remote"},
        },
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response_object(response)["connectors"] == {
        "composio": {"enabled": True},
        "microsoft_365": {"mode": "remote"},
        "cua_driver": {"enabled": False, "state": "disabled"},
        "headroom": {"enabled": False, "state": "disabled"},
        "configuration_error": False,
    }
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert len(entries) == 2
    by_name = {
        string_payload(object_payload(entry)["name"]): object_payload(entry)
        for entry in entries
    }
    assert by_name["ModelGlot Microsoft 365 Remote"] == {
        "name": "ModelGlot Microsoft 365 Remote",
        "url": "https://microsoft365.mcp.claude.com/mcp",
        "transport": "http",
        "oauth": True,
    }

    custom = {"name": "User MCP", "clientSecret": "user-client-secret"}
    config = decode_object(profile.read_text())
    array_payload(config["managedMcpServers"]).insert(0, custom)
    profile.write_text(json.dumps(config))
    status = client.get(ROOT)
    assert status.status_code == 200
    assert "user-client-secret" not in status.text
    assert "managedMcpServers" not in status.text

    response = client.put(
        ROOT + "/connectors",
        json={"composio": {"enabled": False}, "microsoft_365": {"mode": "disabled"}},
    )
    assert response.status_code == 200
    assert array_payload(decode_object(profile.read_text())["managedMcpServers"]) == [
        custom
    ]


def test_desktop_local_connector_save_preserves_remote_entries(
    client: TestClient,
    tmp_path: Path,
) -> None:
    cua = tmp_path / "cua-driver.exe"
    cua.write_text("test executable", encoding="utf-8")
    service = runtime_for_app(cast(FastAPI, client.app)).integrations
    service._connector_executable_resolver = lambda connector_id: cua
    service._connector_mcp_validator = lambda _connector_id, _command: None
    assert client.post(ROOT + "/connect").status_code == 200
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    config = decode_object(profile.read_text())
    remote = {
        "name": "ModelGlot Composio",
        "transport": "http",
        "url": "https://connect.composio.dev/mcp",
        "oauth": True,
        "customField": {"preserved": True},
    }
    config["managedMcpServers"] = [remote]
    profile.write_text(json.dumps(config), encoding="utf-8")

    response = client.put(
        ROOT + "/connectors",
        json={"cua_driver": {"enabled": True}},
    )

    assert response.status_code == 200
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert entries[0] == remote
    assert object_payload(entries[1])["name"] == "ModelGlot Cua Driver"


def test_desktop_local_connector_choices_are_additive_and_preserve_omitted_state(
    client: TestClient,
    tmp_path: Path,
) -> None:
    cua = tmp_path / "cua-driver.exe"
    cua.write_text("test executable", encoding="utf-8")
    headroom = tmp_path / "headroom.exe"
    headroom.write_text("test executable", encoding="utf-8")
    service = runtime_for_app(cast(FastAPI, client.app)).integrations
    service._connector_executable_resolver = lambda connector_id: {
        "cua-driver": cua,
        "headroom": headroom,
    }[connector_id]
    service._connector_mcp_validator = lambda _connector_id, _command: None
    assert client.post(ROOT + "/connect").status_code == 200
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"

    response = client.put(
        ROOT + "/connectors",
        json={
            "composio": {"enabled": True},
            "microsoft_365": {"mode": "disabled"},
            "cua_driver": {"enabled": True},
            "headroom": {"enabled": True},
        },
    )
    assert response.status_code == 200
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    by_name = {
        string_payload(object_payload(entry)["name"]): object_payload(entry)
        for entry in entries
    }
    assert object_payload(by_name["ModelGlot Cua Driver"]["toolPolicy"]) == {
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
    }
    assert "ModelGlot Headroom" in by_name

    response = client.put(
        ROOT + "/connectors",
        json={
            "composio": {"enabled": True},
            "microsoft_365": {"mode": "disabled"},
        },
    )
    assert response.status_code == 200
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert "ModelGlot Cua Driver" in {
        string_payload(object_payload(entry)["name"]) for entry in entries
    }
    assert "ModelGlot Headroom" in {
        string_payload(object_payload(entry)["name"]) for entry in entries
    }

    response = client.put(
        ROOT + "/connectors",
        json={
            "composio": {"enabled": True},
            "microsoft_365": {"mode": "disabled"},
            "cua_driver": {"enabled": False},
        },
    )
    assert response.status_code == 200
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    names = {string_payload(object_payload(entry)["name"]) for entry in entries}
    assert "ModelGlot Cua Driver" not in names
    assert "ModelGlot Headroom" in names


def test_desktop_local_connector_validation_failure_does_not_mutate_profile(
    client: TestClient,
    tmp_path: Path,
) -> None:
    cua = tmp_path / "cua-driver.exe"
    cua.write_text("test executable", encoding="utf-8")
    headroom = tmp_path / "headroom.exe"
    headroom.write_text("test executable", encoding="utf-8")
    service = runtime_for_app(cast(FastAPI, client.app)).integrations
    service._connector_executable_resolver = lambda connector_id: {
        "cua-driver": cua,
        "headroom": headroom,
    }[connector_id]

    def validate(connector_id: str, _command: Path) -> None:
        if connector_id == "headroom":
            raise desktop.ManagedMcpValidationError("private validator output")

    service._connector_mcp_validator = validate
    assert client.post(ROOT + "/connect").status_code == 200
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    before = profile.read_bytes()

    response = client.put(
        ROOT + "/connectors",
        json={
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "remote"},
            "cua_driver": {"enabled": True},
            "headroom": {"enabled": True},
        },
    )

    assert response.status_code == 400
    assert "private validator output" not in response.text
    assert "No profile changes were written" in response.text
    assert profile.read_bytes() == before


def test_desktop_connect_validates_and_applies_connector_choices(
    client: TestClient,
) -> None:
    invalid = client.post(
        ROOT + "/connect",
        json={
            "composio": {"enabled": True},
            "microsoft_365": {
                "mode": "remote",
                "tenant_id": "secret-guid",
                "client_id": "bad",
            },
        },
    )
    assert invalid.status_code == 422
    assert "secret-guid" not in invalid.text
    assert not desktop.config_root().exists()

    response = client.post(
        ROOT + "/connect",
        json={
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "remote"},
        },
    )
    assert response.status_code == 200
    connectors = object_payload(response_object(response)["connectors"])
    assert connectors["composio"] == {"enabled": False}
    assert connectors["microsoft_365"] == {"mode": "remote"}
    assert connectors["configuration_error"] is False
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    entries = array_payload(decode_object(profile.read_text())["managedMcpServers"])
    assert entries == [
        {
            "name": "ModelGlot Microsoft 365 Remote",
            "url": "https://microsoft365.mcp.claude.com/mcp",
            "transport": "http",
            "oauth": True,
        }
    ]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"composio": {"enabled": "yes"}, "microsoft_365": {"mode": "disabled"}},
        {
            "composio": {"enabled": False},
            "microsoft_365": {
                "mode": "local",
                "tenant_id": "secret-guid",
            },
        },
        {
            "composio": {"enabled": "yes"},
            "microsoft_365": {"mode": "disabled"},
        },
        {
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
            "cua_driver": {"enabled": "yes"},
        },
        {
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
            "headroom": {"enabled": 1},
        },
        {
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
            "cua_driver": {"enabled": "yes"},
        },
        {
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
            "headroom": {"enabled": 1},
        },
        {
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
            "tools": [{"name": "validation-secret"}],
            "messages": [{"role": "secret-guid"}],
        },
    ],
)
def test_desktop_connector_validation_never_writes_or_echoes_input(
    client: TestClient, payload: dict[str, object]
) -> None:
    assert client.post(ROOT + "/connect").status_code == 200
    profile = desktop.config_root() / "configLibrary" / f"{desktop.MODELGLOT_ID}.json"
    before = profile.read_bytes()
    with patch("modelglot.api.app.trace_event") as trace:
        response = client.put(ROOT + "/connectors", json=payload)
    assert response.status_code == 422
    assert profile.read_bytes() == before
    assert "secret-guid" not in response.text
    assert "validation-secret" not in response.text
    assert "secret-guid" not in json.dumps(trace.call_args_list)
    assert "validation-secret" not in json.dumps(trace.call_args_list)


@pytest.mark.parametrize(
    "action", ["", "/connect", "/disconnect", "/refresh", "/connectors"]
)
def test_desktop_admin_routes_reject_other_origins(
    client: TestClient, action: str
) -> None:
    response = client.request(
        "GET" if not action else "PUT" if action == "/connectors" else "POST",
        ROOT + action,
        headers={"Origin": "https://evil.test"},
        json={
            "composio": {"enabled": False},
            "microsoft_365": {"mode": "disabled"},
        }
        if action == "/connectors"
        else None,
    )
    assert response.status_code == 403
    assert not desktop.config_root().exists()


def test_managed_desktop_error_is_safe(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def managed():
        raise desktop.ManagedDesktopError("private-policy-secret")

    monkeypatch.setattr(desktop, "check_unmanaged", managed)
    response = client.post(ROOT + "/connect")
    assert response.status_code == 400
    assert "private-policy-secret" not in response.text
    assert "organization" in response.json()["detail"]


def test_desktop_model_view_preserves_labels_and_query_precedence() -> None:
    ref = "nvidia_nim/nemotron-3.5"
    settings = Settings().model_copy(
        update={
            "model": ref,
            "model_opus": None,
            "model_haiku": None,
            "model_fallbacks": (),
            "proxy_auth_enabled": False,
        }
    )
    with TestClient(create_test_app(settings)) as client:
        headers = {"X-ModelGlot-Model-View": "claude-desktop"}
        payload = response_object(client.get("/v1/models", headers=headers))
        models = [
            row
            for row in array_payload(payload["data"])
            if "/" in string_payload(object_payload(row)["id"])
        ]
        assert [object_payload(row)["id"] for row in models] == [
            desktop_model_id(ref),
            desktop_model_id(ref, no_thinking=True),
        ]
        assert [
            string_payload(object_payload(row)["display_name"]) for row in models
        ] == [
            "Nemotron 3.5",
            "Nemotron 3.5 (no thinking)",
        ]
        regular = response_payload(client.get("/v1/models"))
        assert (
            response_payload(client.get("/v1/models?view=claude", headers=headers))
            == regular
        )
        assert (
            client.get(
                "/v1/models", headers={"X-ModelGlot-Model-View": "invalid"}
            ).status_code
            == 422
        )
    route = ModelRouter(settings).resolve(
        string_payload(object_payload(models[0])["id"])
    )
    assert route.primary.provider_model_ref == ref
    assert (
        ModelRouter(settings)
        .resolve(string_payload(object_payload(models[1])["id"]))
        .reasoning_preference.value
        == "off"
    )


@pytest.mark.parametrize(
    "model",
    [
        "claude-modelglot/",
        "claude-modelglot/zz",
        "claude-modelglot",
        desktop_model_id("unknown/model"),
    ],
)
def test_invalid_desktop_model_never_routes_to_default(model: str) -> None:
    with pytest.raises(InvalidRequestError):
        ModelRouter(Settings()).resolve(model)


@pytest.mark.parametrize("no_thinking", [False, True])
def test_desktop_token_count_routes_to_original_provider(no_thinking: bool) -> None:
    ref = "groq/desktop-model"
    app = create_test_app(Settings(proxy_auth_enabled=False))
    with (
        TestClient(app) as client,
        patch("modelglot.api.routes.get_token_count", return_value=7),
        patch("modelglot.api.handlers.token_count.trace_event") as trace,
    ):
        response = client.post(
            "/v1/messages/count_tokens",
            json={
                "model": desktop_model_id(ref, no_thinking=no_thinking),
                "messages": [{"role": "user", "content": "hello"}],
            },
        )
    assert response.status_code == 200
    assert response.json()["input_tokens"] == 7
    routed = next(
        call.kwargs
        for call in trace.call_args_list
        if call.kwargs["stage"] == "routing"
    )
    assert routed["provider_model_ref"] == ref


def test_pending_windows_migration_reports_recovery_without_writes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(desktop.sys, "platform", "win32")
    legacy = desktop.legacy_windows_root()
    assert legacy is not None
    legacy.mkdir()
    history = legacy / "history.json"
    history.write_text('{"chat":"keep"}')
    response = client.post(ROOT + "/connect")
    assert response.status_code == 400
    detail = response_object(response)["detail"]
    assert "Launch Claude Desktop" in string_payload(detail)
    assert "quit" in string_payload(detail)
    assert "retry Connect" in string_payload(detail)
    assert not desktop.config_root().exists()
    assert history.read_text() == '{"chat":"keep"}'
