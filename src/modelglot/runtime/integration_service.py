"""Own integration workflows while sharing configuration publication ordering."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Literal

from loguru import logger

from modelglot.application.errors import (
    ApplicationError,
    ApplicationUnavailableError,
    InvalidRequestError,
)
from modelglot.application.model_catalog import ModelCatalog, read_model_catalog
from modelglot.application.readiness import InitializationWait
from modelglot.config.paths import (
    claude_desktop_disconnect_path,
    codex_model_catalog_path,
)
from modelglot.config.server_urls import local_proxy_root_url
from modelglot.config.settings import Settings
from modelglot.core.async_rwlock import AsyncReadWriteLock
from modelglot.core.async_tasks import run_sync_owned
from modelglot.core.json_types import JsonObject
from modelglot.harnesses import (
    claude_desktop_integration,
    claude_integration,
    claude_onboarding,
    codex_integration,
    dsh_desktop_integration,
    jetbrains_acp_integration,
    vscode_chat_integration,
)

from .connector_components import resolve_connector_executable, validate_connector_mcp
from .provider_manager import ProviderRuntimeManager

IntegrationAction = Literal["status", "connect", "disconnect", "refresh", "configure"]


@dataclass
class _IntegrationUpdate:
    state: Literal["starting", "ready", "failed"] = "ready"
    changed: bool = False
    message: str | None = None
    task: asyncio.Task[None] | None = None
    access: AsyncReadWriteLock = field(default_factory=AsyncReadWriteLock)

    def snapshot(self) -> JsonObject:
        return {"state": self.state, "changed": self.changed, "message": self.message}

    def complete(self, changed: bool = False) -> None:
        self.state = "ready"
        self.changed = changed
        self.message = None


@dataclass(frozen=True)
class _ClaudeDesktopConnectorSelection:
    composio: bool | None
    microsoft_365_mode: str | None
    cua_driver: bool | None = None
    headroom: bool | None = None


class IntegrationService:
    """Own integration state and background refreshes, borrowing runtime resources."""

    def __init__(
        self,
        provider_manager: ProviderRuntimeManager,
        *,
        config_publication: AsyncReadWriteLock,
        is_draining: Callable[[], bool],
        has_pending_restart: Callable[[], bool],
        connector_executable_resolver: Callable[[str], Path] = (
            resolve_connector_executable
        ),
        connector_mcp_validator: Callable[[str, Path], None] = validate_connector_mcp,
    ) -> None:
        self.provider_manager = provider_manager
        self._config_publication = config_publication
        self._is_draining = is_draining
        self._has_pending_restart = has_pending_restart
        self._connector_executable_resolver = connector_executable_resolver
        self._connector_mcp_validator = connector_mcp_validator
        self._claude_update = _IntegrationUpdate()
        self._desktop_update = _IntegrationUpdate()
        self._codex_update = _IntegrationUpdate()
        self._jetbrains_update = _IntegrationUpdate()
        self._vscode_update = _IntegrationUpdate()
        self._vscode_dirty = False
        self._dsh_update = _IntegrationUpdate()
        self._dsh_dirty = False
        self._dsh_action_revision = 0

    @property
    def settings(self) -> Settings:
        return self.provider_manager.current_settings()

    def _updates(self) -> dict[str, _IntegrationUpdate]:
        return {
            "vscode-chat": self._vscode_update,
            "claude-vscode": self._claude_update,
            "claude-desktop": self._desktop_update,
            "dsh-desktop": self._dsh_update,
            "codex": self._codex_update,
            "jetbrains-acp": self._jetbrains_update,
        }

    def snapshot(self) -> JsonObject:
        return {name: update.snapshot() for name, update in self._updates().items()}

    async def start(self) -> None:
        self.catalog_changed()
        await self.refresh_claude_vscode()
        await self.refresh_codex_integration()
        self._start_integration_update(
            self._desktop_update,
            partial(self._claude_desktop, "refresh", validate_mcp=False),
        )
        await self.refresh_jetbrains_acp()

    def cancel_background_tasks(self) -> None:
        for update in self._updates().values():
            if update.task is not None and not update.task.done():
                update.task.cancel()

    async def wait_background_tasks(self) -> None:
        tasks = tuple(
            update.task
            for update in self._updates().values()
            if update.task is not None
        )
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                logger.warning(
                    "Background initialization ended with exc_type={}",
                    type(result).__name__,
                )

    async def vscode_chat_status(self) -> JsonObject:
        return await self._vscode_chat("status")

    async def connect_vscode_chat(self) -> JsonObject:
        return await self._vscode_chat("connect")

    async def disconnect_vscode_chat(self) -> JsonObject:
        return await self._vscode_chat("disconnect")

    async def refresh_vscode_chat(self) -> JsonObject:
        self._check_integration_available()
        self.catalog_changed()
        return {"update": self._vscode_update.snapshot()}

    def catalog_changed(self) -> None:
        if self._is_draining():
            return
        self._schedule_dsh_refresh()
        self._vscode_dirty = True
        update = self._vscode_update
        if update.task is not None and not update.task.done():
            return
        update.state, update.changed, update.message = "starting", False, None

        async def drain() -> None:
            while self._vscode_dirty:
                self._vscode_dirty = False
                try:
                    result = await self._vscode_chat("refresh")
                    update.complete(update.changed or result.get("changed") is True)
                except ApplicationError as exc:
                    update.state, update.message = "failed", exc.message
                except Exception as exc:
                    update.state = "failed"
                    update.message = "Could not update VS Code models. Retry shortly."
                    logger.warning(
                        "VS Code integration update failed: exc_type={}",
                        type(exc).__name__,
                    )
                if self._vscode_dirty:
                    update.state = "starting"

        update.task = asyncio.create_task(drain(), name="modelglot-vscode-models")

    def _schedule_dsh_refresh(self) -> None:
        self._dsh_dirty = True
        update = self._dsh_update
        if update.task is not None and not update.task.done():
            return
        update.state, update.changed, update.message = "starting", False, None

        async def drain() -> None:
            while self._dsh_dirty:
                self._dsh_dirty = False
                try:
                    result = await self._dsh_desktop("refresh")
                    update.complete(update.changed or result.get("changed") is True)
                except ApplicationError as exc:
                    update.state, update.message = "failed", exc.message
                except Exception as exc:
                    update.state = "failed"
                    update.message = (
                        "Could not update DeepSeek Harness Desktop. Retry shortly."
                    )
                    logger.warning(
                        "DeepSeek Harness Desktop update failed: exc_type={}",
                        type(exc).__name__,
                    )
                if self._dsh_dirty:
                    update.state = "starting"

        update.task = asyncio.create_task(drain(), name="modelglot-dsh-desktop-models")

    async def dsh_desktop_status(self) -> JsonObject:
        return await self._dsh_desktop("status")

    async def connect_dsh_desktop(self) -> JsonObject:
        return await self._dsh_desktop("connect")

    async def disconnect_dsh_desktop(self) -> JsonObject:
        return await self._dsh_desktop("disconnect")

    async def refresh_dsh_desktop(self) -> JsonObject:
        self._check_integration_available()
        self._schedule_dsh_refresh()
        return {"update": self._dsh_update.snapshot()}

    async def _dsh_desktop(self, action: IntegrationAction) -> JsonObject:
        if action in {"connect", "disconnect"}:
            self._check_integration_available()
            self._dsh_action_revision += 1
        action_revision = self._dsh_action_revision

        def status_reader() -> Callable[[str, str, bool], JsonObject]:
            catalog = read_model_catalog(self.provider_manager)
            return lambda url, token, ready: dsh_desktop_integration.status(
                dsh_desktop_integration.config_home(),
                url,
                token,
                catalog,
            )

        def disconnect(url: str, token: str, ready: bool) -> JsonObject:
            return dsh_desktop_integration.disconnect(
                dsh_desktop_integration.config_home(),
            )

        try:
            if action == "status":
                for _ in range(2):
                    settings = self.settings
                    revision = self.provider_manager.catalog_status()[
                        "catalog_revision"
                    ]
                    result = await self._read_status(self._dsh_update, status_reader())
                    if (
                        settings is self.settings
                        and revision
                        == self.provider_manager.catalog_status()["catalog_revision"]
                    ):
                        return result
                raise ApplicationUnavailableError(
                    "ModelGlot models changed during the check. Retry shortly."
                )
            if action == "disconnect":
                return await self._run_integration(self._dsh_update, action, disconnect)
            if action == "refresh":
                current = await self._read_status(
                    self._dsh_update,
                    lambda url, token, ready: {
                        "connected": dsh_desktop_integration.has_provider(
                            dsh_desktop_integration.config_home()
                        )
                    },
                )
                if not current["connected"]:
                    return {"changed": False}
            while True:
                snapshot = self.provider_manager.catalog_snapshot()
                revision = self.provider_manager.catalog_status()["catalog_revision"]
                async with (
                    self._dsh_update.access.write(),
                    self._config_publication.read(),
                ):
                    self._check_integration_available()
                    if action_revision != self._dsh_action_revision:
                        return await run_sync_owned(
                            partial(
                                status_reader(),
                                local_proxy_root_url(self.settings),
                                self.settings.proxy_auth_token,
                                True,
                            )
                        )
                    if (
                        snapshot.current_settings() is not self.settings
                        or revision
                        != self.provider_manager.catalog_status()["catalog_revision"]
                    ):
                        continue
                    catalog = read_model_catalog(snapshot)
                    url = local_proxy_root_url(self.settings)
                    token = self.settings.proxy_auth_token

                    def operate(
                        catalog: ModelCatalog = catalog,
                        url: str = url,
                        token: str = token,
                    ) -> JsonObject:
                        home = dsh_desktop_integration.config_home()
                        if action == "refresh":
                            return {
                                "changed": dsh_desktop_integration.refresh_connected(
                                    home,
                                    url,
                                    token,
                                    catalog,
                                )
                            }
                        return dsh_desktop_integration.configure(
                            home,
                            url,
                            token,
                            catalog,
                        )

                    result = await run_sync_owned(operate)
                    if action == "connect":
                        self._dsh_update.complete()
                    return result
        except dsh_desktop_integration.DshConfigError as exc:
            raise InvalidRequestError(str(exc)) from None
        except ValueError:
            raise InvalidRequestError(
                "Could not read DeepSeek Harness Desktop configuration. Correct the invalid document and retry."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not update DeepSeek Harness Desktop files. Finish native configuration edits, check file permissions, and retry."
            ) from None

    async def _vscode_chat(self, action: IntegrationAction) -> JsonObject:
        try:
            if action == "status":
                return await self._read_status(
                    self._vscode_update,
                    lambda url, token, ready: vscode_chat_integration.status(
                        vscode_chat_integration.config_path()
                    ),
                )
            if action == "refresh":
                status = await self._read_status(
                    self._vscode_update,
                    lambda url, token, ready: vscode_chat_integration.status(
                        vscode_chat_integration.config_path()
                    ),
                )
                if not status["connected"]:
                    return {"changed": False}
            while True:
                snapshot = (
                    self.provider_manager.catalog_snapshot()
                    if action in {"connect", "refresh"}
                    else None
                )
                revision = self.provider_manager.catalog_status()["catalog_revision"]
                async with (
                    self._vscode_update.access.write(),
                    self._config_publication.read(),
                ):
                    self._check_integration_available()
                    if snapshot is not None and (
                        snapshot.current_settings() is not self.settings
                        or revision
                        != self.provider_manager.catalog_status()["catalog_revision"]
                    ):
                        continue
                    catalog = (
                        read_model_catalog(snapshot) if snapshot is not None else None
                    )
                    url = local_proxy_root_url(self.settings)
                    token = self.settings.proxy_auth_token

                    def operate(
                        catalog: ModelCatalog | None = catalog,
                        url: str = url,
                        token: str = token,
                    ) -> JsonObject:
                        path = vscode_chat_integration.config_path()
                        changed = False
                        if action == "disconnect":
                            vscode_chat_integration.disconnect(path)
                        elif catalog is not None:
                            changed = vscode_chat_integration.configure(
                                path,
                                url,
                                token,
                                catalog.models,
                                only_existing=action == "refresh",
                            )
                        if action == "refresh":
                            return {"changed": changed}
                        return vscode_chat_integration.status(path)

                    result = await run_sync_owned(operate)
                    if action in {"connect", "disconnect"}:
                        self._vscode_update.complete()
                    return result
        except ValueError:
            raise InvalidRequestError(
                "Could not configure VS Code Chat. Check chatLanguageModels.json for invalid JSON or conflicting ModelGlot groups."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not access chatLanguageModels.json. Finish configuration edits, check file permissions, and retry."
            ) from None

    async def claude_vscode_status(self) -> JsonObject:
        return await self._claude_vscode("status")

    async def connect_claude_vscode(self) -> JsonObject:
        return await self._claude_vscode("connect")

    async def disconnect_claude_vscode(self) -> JsonObject:
        return await self._claude_vscode("disconnect")

    async def claude_onboarding_status(self) -> JsonObject:
        return await self._claude_onboarding(complete=False)

    async def complete_claude_onboarding(self) -> JsonObject:
        return await self._claude_onboarding(complete=True)

    async def _claude_onboarding(self, *, complete: bool) -> JsonObject:
        def operate() -> JsonObject:
            operation = (
                claude_onboarding.complete if complete else claude_onboarding.status
            )
            return operation(claude_onboarding.state_path())

        try:
            if complete:
                async with (
                    self._claude_update.access.write(),
                    self._config_publication.read(),
                ):
                    self._check_integration_available()
                    return await run_sync_owned(operate)
            async with self._claude_update.access.read():
                self._check_integration_available()
                result = await run_sync_owned(operate)
                self._check_integration_available()
                return result
        except ValueError:
            raise InvalidRequestError(
                "Could not read Claude onboarding state. Check the JSON in .claude.json."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not access .claude.json. Check file permissions and try again."
            ) from None

    def _check_integration_available(self) -> None:
        if self._is_draining() or self._has_pending_restart():
            raise ApplicationUnavailableError(
                "Wait for ModelGlot to restart before changing the integration."
            )

    async def _read_status(
        self,
        update: _IntegrationUpdate,
        operation: Callable[[str, str, bool], JsonObject],
        *,
        mask_when_unready: bool = False,
    ) -> JsonObject:
        for _ in range(2):
            async with update.access.read():
                self._check_integration_available()
                generation = self.provider_manager.current_generation_id
                url = local_proxy_root_url(self.settings)
                token = self.settings.proxy_auth_token
                ready = update.state == "ready"
                failure: ValueError | OSError | None = None
                result: JsonObject = {}
                try:
                    result = await run_sync_owned(partial(operation, url, token, ready))
                except (ValueError, OSError) as exc:
                    failure = exc
                self._check_integration_available()
                if generation != self.provider_manager.current_generation_id or (
                    mask_when_unready and not ready and update.state == "ready"
                ):
                    continue
                if failure is not None:
                    raise failure
                if mask_when_unready and update.state != "ready":
                    result["connected"] = None
                result["update"] = update.snapshot()
                return result
        raise ApplicationUnavailableError(
            "ModelGlot configuration changed during the check. Retry shortly."
        )

    async def _run_integration(
        self,
        update: _IntegrationUpdate,
        action: IntegrationAction,
        operation: Callable[[str, str, bool], JsonObject],
        *,
        mask_when_unready: bool = False,
    ) -> JsonObject:
        if action == "status":
            return await self._read_status(
                update, operation, mask_when_unready=mask_when_unready
            )
        async with update.access.write(), self._config_publication.read():
            self._check_integration_available()
            url = local_proxy_root_url(self.settings)
            token = self.settings.proxy_auth_token
            result = await run_sync_owned(partial(operation, url, token, True))
            update.complete(action == "refresh" and result.get("changed") is True)
            return result

    def _start_integration_update(
        self,
        update: _IntegrationUpdate,
        operation: Callable[[], Awaitable[JsonObject]],
    ) -> JsonObject:
        self._check_integration_available()
        if update.task is None or update.task.done():
            update.state, update.changed, update.message = "starting", False, None

            async def run() -> None:
                try:
                    result = await operation()
                    update.complete(result.get("changed") is True)
                except ApplicationError as exc:
                    update.state, update.message = "failed", exc.message
                except Exception as exc:
                    update.state = "failed"
                    update.message = (
                        "Could not update integration settings. Retry shortly."
                    )
                    logger.warning(
                        "Integration update failed: exc_type={}", type(exc).__name__
                    )

            update.task = asyncio.create_task(
                run(), name="modelglot-integration-update"
            )
        return {"update": update.snapshot()}

    async def refresh_claude_vscode(self) -> JsonObject:
        return self._start_integration_update(
            self._claude_update, partial(self._claude_vscode, "refresh")
        )

    async def refresh_codex_integration(self) -> JsonObject:
        return self._start_integration_update(
            self._codex_update, partial(self._codex_integration, "refresh")
        )

    async def jetbrains_acp_status(self) -> JsonObject:
        return await self._jetbrains_acp("status")

    async def connect_jetbrains_acp(self) -> JsonObject:
        return await self._jetbrains_acp("connect")

    async def disconnect_jetbrains_acp(self) -> JsonObject:
        return await self._jetbrains_acp("disconnect")

    async def refresh_jetbrains_acp(self) -> JsonObject:
        return self._start_integration_update(
            self._jetbrains_update, partial(self._jetbrains_acp, "refresh")
        )

    async def _jetbrains_acp(self, action: IntegrationAction) -> JsonObject:
        def operate(url: str, token: str, ready: bool) -> JsonObject:
            path = jetbrains_acp_integration.config_path()
            if action == "refresh":
                return {
                    "changed": jetbrains_acp_integration.refresh_connected(
                        path, url, token
                    )
                }
            return jetbrains_acp_integration.configure(
                path, url, token, None if action == "status" else action == "connect"
            )

        try:
            return await self._run_integration(self._jetbrains_update, action, operate)
        except jetbrains_acp_integration.SetupError as exc:
            raise InvalidRequestError(str(exc)) from None
        except ValueError:
            raise InvalidRequestError(
                "Could not read Claude Agent in JetBrains (ACP) configuration. Check the JSON in acp.json and the installed Claude Agent metadata."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not access Claude Agent in JetBrains (ACP) files. Finish any configuration edits, check file permissions, and retry."
            ) from None

    async def claude_desktop_status(self) -> JsonObject:
        return await self._claude_desktop("status")

    def _resolve_connector_command(
        self, connector_id: str, *, required: bool
    ) -> Path | None:
        try:
            return self._connector_executable_resolver(connector_id)
        except claude_desktop_integration.ManagedMcpExecutableError as exc:
            if required:
                raise InvalidRequestError(str(exc)) from None
            return None

    def _claude_desktop_connector_options(
        self,
        *,
        composio: bool | None,
        microsoft_365_mode: str | None,
        cua_driver: bool | None = None,
        headroom: bool | None = None,
    ) -> claude_desktop_integration.ManagedMcpOptions:
        cua_driver_command = (
            self._resolve_connector_command("cua-driver", required=cua_driver is True)
            if cua_driver is not None
            else None
        )
        headroom_command = (
            self._resolve_connector_command("headroom", required=headroom is True)
            if headroom is not None
            else None
        )
        try:
            if cua_driver is True and cua_driver_command is not None:
                self._connector_mcp_validator("cua-driver", cua_driver_command)
            if headroom is True and headroom_command is not None:
                self._connector_mcp_validator("headroom", headroom_command)
        except claude_desktop_integration.ManagedMcpValidationError:
            raise InvalidRequestError(
                "The selected Claude Desktop connector did not complete its MCP validation. No profile changes were written."
            ) from None
        return claude_desktop_integration.ManagedMcpOptions(
            composio=composio is True,
            microsoft365=microsoft_365_mode == "remote",
            cua_driver=cua_driver is True,
            headroom=headroom is True,
            cua_driver_command=cua_driver_command,
            headroom_command=headroom_command,
            preserve_composio=composio is None,
            preserve_microsoft365=microsoft_365_mode is None,
            preserve_cua_driver=cua_driver is None,
            preserve_headroom=headroom is None,
        )

    def _claude_desktop_refresh_options(
        self,
        *,
        validate_mcp: bool,
    ) -> claude_desktop_integration.ManagedMcpOptions | None:
        inspection = claude_desktop_integration.inspect_managed_mcp_servers(
            claude_desktop_integration.config_root()
        )
        if not inspection.managed_mcp_present:
            return None
        local_entries: dict[
            str, list[claude_desktop_integration.DesktopManagedMcpEntry]
        ] = {}
        for entry in inspection.entries:
            if entry.modelglot_owned and entry.connector_id in {
                "cua-driver",
                "headroom",
            }:
                local_entries.setdefault(entry.connector_id, []).append(entry)
        cua_command: Path | None = None
        headroom_command: Path | None = None
        for connector_id, entries in local_entries.items():
            if len(entries) != 1:
                continue
            entry = entries[0]
            if not entry.identity_valid or entry.command is None:
                continue
            if not Path(entry.command).is_file():
                continue
            try:
                command = self._connector_executable_resolver(connector_id)
            except claude_desktop_integration.ManagedMcpExecutableError:
                continue
            if Path(command).resolve(strict=False) != Path(entry.command).resolve(
                strict=False
            ):
                continue
            if validate_mcp:
                self._connector_mcp_validator(connector_id, command)
            if connector_id == "cua-driver":
                cua_command = command
            else:
                headroom_command = command
        return claude_desktop_integration.ManagedMcpOptions(
            preserve_composio=True,
            preserve_microsoft365=True,
            preserve_cua_driver=cua_command is None,
            preserve_headroom=headroom_command is None,
            cua_driver=cua_command is not None,
            headroom=headroom_command is not None,
            cua_driver_command=cua_command,
            headroom_command=headroom_command,
        )

    async def configure_claude_desktop_connectors(
        self,
        *,
        composio: bool | None,
        microsoft_365_mode: str | None,
        cua_driver: bool | None = None,
        headroom: bool | None = None,
    ) -> JsonObject:
        selection = _ClaudeDesktopConnectorSelection(
            composio=composio,
            microsoft_365_mode=microsoft_365_mode,
            cua_driver=cua_driver,
            headroom=headroom,
        )
        return await self._claude_desktop("configure", selection)

    async def connect_claude_desktop(
        self,
        *,
        composio: bool | None = None,
        microsoft_365_mode: str = "disabled",
        cua_driver: bool | None = None,
        headroom: bool | None = None,
    ) -> JsonObject:
        selection = (
            None
            if composio is None
            and microsoft_365_mode == "disabled"
            and cua_driver is None
            and headroom is None
            else _ClaudeDesktopConnectorSelection(
                composio=composio is True,
                microsoft_365_mode=microsoft_365_mode,
                cua_driver=cua_driver,
                headroom=headroom,
            )
        )
        return await self._claude_desktop("connect", selection)

    async def disconnect_claude_desktop(self) -> JsonObject:
        return await self._claude_desktop("disconnect")

    async def refresh_claude_desktop(self) -> JsonObject:
        return self._start_integration_update(
            self._desktop_update, partial(self._claude_desktop, "refresh")
        )

    async def _claude_desktop(
        self,
        action: IntegrationAction,
        selection: _ClaudeDesktopConnectorSelection | None = None,
        *,
        validate_mcp: bool = True,
    ) -> JsonObject:
        def operate(url: str, token: str, ready: bool) -> JsonObject:
            root = claude_desktop_integration.config_root()
            if action == "refresh":
                managed_mcp = self._claude_desktop_refresh_options(
                    validate_mcp=validate_mcp
                )
                return {
                    "changed": claude_desktop_integration.refresh_connected(
                        root,
                        url,
                        token,
                        disconnect_path=claude_desktop_disconnect_path(),
                        managed_mcp=managed_mcp,
                    )
                }

            if action == "configure":
                if selection is None:
                    raise ValueError("Managed MCP options are required")
                managed_mcp = self._claude_desktop_connector_options(
                    composio=selection.composio,
                    microsoft_365_mode=selection.microsoft_365_mode,
                    cua_driver=selection.cua_driver,
                    headroom=selection.headroom,
                )
                return claude_desktop_integration.configure_managed_mcp(
                    root,
                    url,
                    token,
                    managed_mcp,
                    disconnect_path=claude_desktop_disconnect_path(),
                )
            managed_mcp = (
                None
                if selection is None
                else self._claude_desktop_connector_options(
                    composio=selection.composio,
                    microsoft_365_mode=selection.microsoft_365_mode,
                    cua_driver=selection.cua_driver,
                    headroom=selection.headroom,
                )
            )
            return claude_desktop_integration.configure(
                root,
                url,
                token,
                None if action == "status" else action == "connect",
                disconnect_path=claude_desktop_disconnect_path(),
                managed_mcp=managed_mcp,
            )

        try:
            return await self._run_integration(
                self._desktop_update, action, operate, mask_when_unready=True
            )
        except claude_desktop_integration.ManagedDesktopError:
            raise InvalidRequestError(
                "Claude Desktop is managed by an organization, or its policy could not be read. ModelGlot can configure only unmanaged Desktop installations."
            ) from None
        except claude_desktop_integration.PendingDisconnectError:
            raise InvalidRequestError(
                "Finish disconnecting Claude Desktop before connecting again."
            ) from None
        except claude_desktop_integration.PendingMigrationError:
            raise InvalidRequestError(
                "Claude Desktop has data in its previous Windows location. Launch Claude Desktop once so it can migrate that data, fully quit it, then retry Connect."
            ) from None
        except claude_desktop_integration.ManagedMcpExecutableError as exc:
            raise InvalidRequestError(str(exc)) from None
        except claude_desktop_integration.ManagedMcpValidationError:
            raise InvalidRequestError(
                "The selected Claude Desktop connector did not complete its MCP validation. No profile changes were written."
            ) from None
        except ValueError:
            raise InvalidRequestError(
                "Could not configure Claude Desktop. Check its configuration JSON and ModelGlot disconnect record, and ensure ModelGlot uses a localhost address and a nonempty managed token."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not access Claude Desktop settings or the ModelGlot disconnect record. Fully quit Claude Desktop, check file permissions, and retry."
            ) from None

    async def _claude_vscode(self, action: IntegrationAction) -> JsonObject:
        def operate(url: str, token: str, ready: bool) -> JsonObject:
            path = claude_integration.settings_path()
            if action == "status" and not ready:
                return {
                    "connected": None,
                    "paths": {
                        "vscode_settings": str(path.resolve()),
                        "claude_state": str(claude_onboarding.state_path().absolute()),
                    },
                }
            if action == "refresh":
                return {
                    "changed": claude_integration.refresh_connected(path, url, token)
                }
            if action == "connect":
                claude_integration.configure(path, url, token)
                claude_onboarding.complete(claude_onboarding.state_path())
            result = claude_integration.configure(
                path,
                url,
                token,
                None if action == "status" else action == "connect",
            )
            if action == "status":
                result["paths"] = {
                    "vscode_settings": str(path.resolve()),
                    "claude_state": str(claude_onboarding.state_path().absolute()),
                }
            return result

        try:
            return await self._run_integration(
                self._claude_update, action, operate, mask_when_unready=True
            )
        except ValueError:
            files = (
                "VS Code settings.json and .claude.json"
                if action == "connect"
                else "VS Code settings.json"
            )
            raise InvalidRequestError(
                f"Could not read Claude integration settings. Check the JSON in {files}."
            ) from None
        except OSError:
            files = (
                "VS Code settings.json or .claude.json"
                if action == "connect"
                else "VS Code settings.json"
            )
            raise ApplicationUnavailableError(
                f"Could not access {files}. Check file permissions and try again."
            ) from None

    async def codex_integration_status(self) -> JsonObject:
        return await self._codex_integration("status")

    async def connect_codex(self) -> JsonObject:
        return await self._codex_integration("connect")

    async def disconnect_codex(self) -> JsonObject:
        return await self._codex_integration("disconnect")

    async def _codex_integration(self, action: IntegrationAction) -> JsonObject:
        wait = InitializationWait(None) if action == "refresh" else InitializationWait()
        needs_catalog = action in {"connect", "refresh"}
        try:
            if action == "status":

                def status(url: str, token: str, ready: bool) -> JsonObject:
                    path = codex_integration.config_path()
                    if not ready:
                        return {
                            "connected": None,
                            "paths": {"codex_config": str(path.resolve())},
                        }
                    return codex_integration.configure(
                        path, codex_model_catalog_path(), url
                    )

                return await self._read_status(
                    self._codex_update, status, mask_when_unready=True
                )
            if action == "refresh":
                existing = await self._read_status(
                    self._codex_update,
                    lambda url, token, ready: {
                        "connected": codex_integration.recognizes_connection(
                            codex_integration.config_path(), url
                        )
                    },
                )
                if not existing["connected"]:
                    return {"changed": False}
            while True:
                catalog_version = (
                    await self.provider_manager.wait_for_catalog_file(wait)
                    if needs_catalog
                    else None
                )
                async with (
                    self._codex_update.access.write(),
                    self._config_publication.read(),
                ):
                    self._check_integration_available()
                    if needs_catalog and (
                        catalog_version
                        != (
                            self.provider_manager.current_generation_id,
                            self.provider_manager.catalog_status()["catalog_revision"],
                        )
                    ):
                        continue
                    url = local_proxy_root_url(self.settings)

                    def operate(url: str = url) -> JsonObject:
                        path = codex_integration.config_path()
                        if action == "refresh":
                            return {
                                "changed": codex_integration.refresh_connected(
                                    path, codex_model_catalog_path(), url
                                )
                            }
                        return codex_integration.configure(
                            path,
                            codex_model_catalog_path(),
                            url,
                            action == "connect",
                        )

                    result = await run_sync_owned(operate)
                    if action in {"connect", "disconnect"}:
                        self._codex_update.complete()
                    return result
        except ValueError:
            raise InvalidRequestError(
                "Could not read Codex settings. Check the TOML in config.toml."
            ) from None
        except OSError:
            raise ApplicationUnavailableError(
                "Could not access Codex config.toml. Check file permissions and try again."
            ) from None
