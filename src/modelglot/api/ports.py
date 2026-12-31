"""Runtime capabilities consumed by the HTTP API adapter."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from modelglot.application.code_sessions import CodeApplicationPort
from modelglot.application.connected_accounts import (
    ConnectedAccountLoginMode,
    ConnectedAccountStatus,
)
from modelglot.application.model_metadata import ProviderModelRefreshResult
from modelglot.application.ports import (
    ModelCatalogLogoPort,
    RequestRuntimePort,
    TaskController,
)
from modelglot.application.usage_events import (
    RequestUsageRecord,
    UsageFilters,
    UsageObservation,
)
from modelglot.application.web_tools.ports import WebToolsPort
from modelglot.config.admin.custom_providers import CustomProviderMutation
from modelglot.config.admin.state import ConfigInputValue, ValueState
from modelglot.core.json_types import JsonObject


class AdminIntegrationsPort(Protocol):
    """Integration actions exposed by the local Admin API."""

    async def claude_vscode_status(self) -> JsonObject: ...

    async def claude_onboarding_status(self) -> JsonObject: ...

    async def complete_claude_onboarding(self) -> JsonObject: ...

    async def vscode_chat_status(self) -> JsonObject: ...

    async def connect_vscode_chat(self) -> JsonObject: ...

    async def disconnect_vscode_chat(self) -> JsonObject: ...

    async def refresh_vscode_chat(self) -> JsonObject: ...

    async def connect_claude_vscode(self) -> JsonObject: ...

    async def disconnect_claude_vscode(self) -> JsonObject: ...

    async def refresh_claude_vscode(self) -> JsonObject: ...

    async def dsh_desktop_status(self) -> JsonObject: ...

    async def connect_dsh_desktop(self) -> JsonObject: ...

    async def disconnect_dsh_desktop(self) -> JsonObject: ...

    async def refresh_dsh_desktop(self) -> JsonObject: ...

    async def claude_desktop_status(self) -> JsonObject: ...

    async def configure_claude_desktop_connectors(
        self,
        *,
        composio: bool | None,
        microsoft_365_mode: str | None,
        cua_driver: bool | None = None,
        headroom: bool | None = None,
    ) -> JsonObject: ...

    async def jetbrains_acp_status(self) -> JsonObject: ...

    async def connect_jetbrains_acp(self) -> JsonObject: ...

    async def disconnect_jetbrains_acp(self) -> JsonObject: ...

    async def refresh_jetbrains_acp(self) -> JsonObject: ...

    async def connect_claude_desktop(
        self,
        *,
        composio: bool | None = None,
        microsoft_365_mode: str = "disabled",
        cua_driver: bool | None = None,
        headroom: bool | None = None,
    ) -> JsonObject: ...

    async def disconnect_claude_desktop(self) -> JsonObject: ...

    async def refresh_claude_desktop(self) -> JsonObject: ...

    async def codex_integration_status(self) -> JsonObject: ...

    async def connect_codex(self) -> JsonObject: ...

    async def disconnect_codex(self) -> JsonObject: ...

    async def refresh_codex_integration(self) -> JsonObject: ...


class AdminRuntimePort(Protocol):
    """Runtime operations exposed by the local Admin API."""

    async def apply_admin_config(
        self,
        updates: Mapping[str, ConfigInputValue],
        custom_provider: CustomProviderMutation | None = None,
    ) -> JsonObject: ...

    async def admin_config(self) -> JsonObject: ...

    async def admin_values(self) -> ValueState: ...

    async def admin_status(self) -> JsonObject: ...

    async def token_optimization(self) -> JsonObject: ...

    async def detect_connectors(self, *, force_refresh: bool = False) -> JsonObject: ...

    async def usage(self, filters: UsageFilters) -> JsonObject: ...

    async def pick_folder(self, initial_path: str | None) -> str | None: ...

    async def test_provider(self, provider_id: str) -> JsonObject: ...

    async def refresh_models(self) -> ProviderModelRefreshResult: ...

    async def connected_account_status(
        self, provider_id: str
    ) -> ConnectedAccountStatus: ...

    async def start_connected_account_login(
        self,
        provider_id: str,
        mode: ConnectedAccountLoginMode,
    ) -> ConnectedAccountStatus: ...

    async def cancel_connected_account_login(
        self, provider_id: str
    ) -> ConnectedAccountStatus: ...

    async def disconnect_connected_account(
        self, provider_id: str
    ) -> ConnectedAccountStatus: ...


class UsageEventSink(Protocol):
    """Best-effort final request telemetry owned by the runtime."""

    async def record_usage(
        self,
        record: RequestUsageRecord,
        attempts: tuple[UsageObservation, ...],
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class ApiServices:
    """Complete runtime boundary required to construct the API application."""

    requests: RequestRuntimePort
    admin: AdminRuntimePort
    tasks: TaskController
    web_tools: WebToolsPort
    integrations: AdminIntegrationsPort
    code: CodeApplicationPort | None = None
    usage: UsageEventSink | None = None
    model_catalog_logos: ModelCatalogLogoPort | None = None
