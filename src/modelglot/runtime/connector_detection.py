"""Read-only detection for connector components and client targets."""

import asyncio
import copy
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from loguru import logger

from modelglot.application.connector_catalog import (
    ConnectorAvailability,
    ConnectorComponentStatus,
    ConnectorConfiguration,
    ConnectorInventory,
    ConnectorOwnership,
    ConnectorState,
    ConnectorStatus,
    ConnectorTargetStatus,
    connector_inventory_payload,
)
from modelglot.cli.optimizers import OptimizerManager
from modelglot.config.connector_catalog import (
    CONNECTOR_CATALOG,
    ConnectorDefinition,
    ConnectorTarget,
)
from modelglot.core.json_types import JsonObject, load_json_value
from modelglot.harnesses.claude_desktop_integration import (
    DesktopConnectorInspection,
    inspect_managed_mcp_servers,
)
from modelglot.runtime.token_optimization import (
    OutputLimitExceeded,
    ProcessResult,
    ProcessRunner,
    run_bounded_process,
)

_OptimizerStatusReader = Callable[[], JsonObject]
_DesktopProfileReader = Callable[[], DesktopConnectorInspection]
_ExecutableResolver = Callable[[str], str | None]

_REMOTE_COMPONENTS = {"composio", "microsoft365"}
_HEADROOM_STATUS = re.compile(
    r"^\s*Claude Code:\s*(?:[✓✔✗]\s*)?(Configured|Not configured|Not detected)\b",
    re.MULTILINE | re.IGNORECASE,
)
_RTK_CLAUDE_CONFIGURED = re.compile(
    r"^\s*\[ok\]\s+(?:Hook:\s+rtk hook claude|settings\.json:\s+RTK hook configured)\b",
    re.MULTILINE | re.IGNORECASE,
)
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+\-]{0,63}")
_AGENT = re.compile(r"[a-z][a-z0-9_\-]{0,31}")


@dataclass(frozen=True, slots=True)
class _Component:
    availability: ConnectorAvailability
    ownership: ConnectorOwnership
    installed_version: str | None
    supported_version: str | None
    executable: str | None
    configured_agents: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Probe:
    state: ConnectorState
    configuration: ConnectorConfiguration
    ownership: ConnectorOwnership
    message: str


class ConnectorDetectionService:
    """Collect connector state without installing, configuring, or starting servers."""

    def __init__(
        self,
        *,
        optimizer_status_reader: _OptimizerStatusReader | None = None,
        desktop_profile_reader: _DesktopProfileReader | None = None,
        executable_resolver: _ExecutableResolver = shutil.which,
        process_runner: ProcessRunner = run_bounded_process,
        monotonic: Callable[[], float] = time.monotonic,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        timeout_seconds: float = 5.0,
        cache_ttl_seconds: float = 5.0,
        max_output_bytes: int = 256 * 1024,
    ) -> None:
        if timeout_seconds <= 0 or cache_ttl_seconds < 0 or max_output_bytes <= 0:
            raise ValueError("connector detection bounds must be positive")
        self._optimizer_status_reader = (
            OptimizerManager().status
            if optimizer_status_reader is None
            else optimizer_status_reader
        )
        self._desktop_profile_reader = (
            inspect_managed_mcp_servers
            if desktop_profile_reader is None
            else desktop_profile_reader
        )
        self._resolve = executable_resolver
        self._runner = process_runner
        self._monotonic = monotonic
        self._clock = clock
        self._timeout = timeout_seconds
        self._cache_ttl = cache_ttl_seconds
        self._max_output_bytes = max_output_bytes
        self._cache: JsonObject | None = None
        self._cache_expires_at = float("-inf")
        self._flight: asyncio.Task[JsonObject] | None = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def detect(self, *, force_refresh: bool = False) -> JsonObject:
        """Return a defensive snapshot and coalesce concurrent Admin reads."""

        async with self._lock:
            now = self._monotonic()
            if (
                not force_refresh
                and self._cache is not None
                and now < self._cache_expires_at
            ):
                return copy.deepcopy(self._cache)
            if self._closed:
                raise RuntimeError("connector detection service is closed")
            if self._flight is None or self._flight.done():
                self._flight = asyncio.create_task(self._detect_uncached())
            flight = self._flight
        try:
            result = await asyncio.shield(flight)
        finally:
            if flight.done():
                async with self._lock:
                    if self._flight is flight:
                        self._flight = None
        return copy.deepcopy(result)

    async def close(self) -> None:
        """Reject new work and drain the bounded shared detection."""

        async with self._lock:
            self._closed = True
            flight = self._flight
        if flight is not None:
            await asyncio.shield(flight)

    async def _detect_uncached(self) -> JsonObject:
        optimizer_status = await self._read_optimizer_status()
        desktop = await self._read_desktop_profile()
        components = self._components(optimizer_status)
        cua_probe, headroom_probe, rtk_probe = await asyncio.gather(
            self._probe_cua(components["cua-driver"]),
            self._probe_headroom(components["headroom"]),
            self._probe_rtk(components["rtk"]),
        )
        connectors = tuple(
            self._connector_status(
                definition,
                components=components,
                desktop=desktop,
                cua_probe=cua_probe,
                headroom_probe=headroom_probe,
                rtk_probe=rtk_probe,
            )
            for definition in CONNECTOR_CATALOG.values()
        )
        payload = connector_inventory_payload(
            ConnectorInventory(generated_at=self._clock(), connectors=connectors)
        )
        self._cache = payload
        self._cache_expires_at = self._monotonic() + self._cache_ttl
        return payload

    async def _read_optimizer_status(self) -> JsonObject | None:
        try:
            value = await asyncio.to_thread(self._optimizer_status_reader)
        except Exception as exc:
            logger.debug(
                "Connector component status unavailable: exc_type={}",
                type(exc).__name__,
            )
            return None
        return value if isinstance(value, dict) else None

    async def _read_desktop_profile(self) -> DesktopConnectorInspection:
        try:
            return await asyncio.to_thread(self._desktop_profile_reader)
        except Exception as exc:
            logger.debug(
                "Desktop connector profile unavailable: exc_type={}",
                type(exc).__name__,
            )
            return DesktopConnectorInspection(False, False, False, ())

    def _components(self, status: JsonObject | None) -> dict[str, _Component]:
        tools: Mapping[str, object]
        if status is None or not isinstance(status.get("tools"), dict):
            tools = {}
        else:
            tools = cast("dict[str, object]", status["tools"])
        result: dict[str, _Component] = {}
        for connector_id, definition in CONNECTOR_CATALOG.items():
            if definition.optimizer_tool is None:
                result[connector_id] = _Component(
                    availability=ConnectorAvailability.AVAILABLE,
                    ownership=ConnectorOwnership.VENDOR,
                    installed_version=None,
                    supported_version=None,
                    executable=None,
                    configured_agents=(),
                )
                continue
            result[connector_id] = self._component(tools.get(definition.optimizer_tool))
        return result

    @staticmethod
    def _component(value: object) -> _Component:
        if not isinstance(value, dict):
            return _error_component()
        installed = value.get("installed")
        ownership_value = value.get("ownership")
        installed_version = value.get("installed_version")
        supported_version = value.get("supported_version")
        path = value.get("path")
        configured = value.get("configured", [])
        if (
            not isinstance(installed, bool)
            or ownership_value not in {None, "external", "modelglot-managed"}
            or (installed_version is not None and not _safe_version(installed_version))
            or (supported_version is not None and not _safe_version(supported_version))
            or (path is not None and (not isinstance(path, str) or not path.strip()))
            or not isinstance(configured, list)
            or not all(_safe_agent(agent) for agent in configured)
        ):
            return _error_component()
        if installed and (ownership_value is None or path is None):
            return _error_component()
        if not installed and ownership_value is not None and path is None:
            return _error_component()
        ownership = _ownership(ownership_value)
        if installed:
            availability = ConnectorAvailability.AVAILABLE
        elif ownership_value is None:
            availability = ConnectorAvailability.NOT_INSTALLED
        else:
            availability = ConnectorAvailability.MISSING
        return _Component(
            availability=availability,
            ownership=ownership,
            installed_version=(
                installed_version if isinstance(installed_version, str) else None
            ),
            supported_version=(
                supported_version if isinstance(supported_version, str) else None
            ),
            executable=path if isinstance(path, str) else None,
            configured_agents=tuple(configured),
        )

    def _connector_status(
        self,
        definition: ConnectorDefinition,
        *,
        components: dict[str, _Component],
        desktop: DesktopConnectorInspection,
        cua_probe: _Probe | None,
        headroom_probe: _Probe | None,
        rtk_probe: _Probe | None,
    ) -> ConnectorStatus:
        component = components[definition.connector_id]
        targets: list[ConnectorTargetStatus] = []
        for target in definition.supported_targets:
            if target is ConnectorTarget.CLAUDE_DESKTOP_3P:
                if definition.connector_id in _REMOTE_COMPONENTS:
                    target_status = self._remote_desktop_target(
                        definition.connector_id, desktop
                    )
                else:
                    target_status = self._local_desktop_target(
                        definition.connector_id,
                        component,
                        desktop,
                    )
            elif definition.connector_id == "cua-driver":
                target_status = self._probe_target(component, cua_probe)
            elif definition.connector_id == "headroom":
                target_status = self._probe_target(component, headroom_probe)
            else:
                target_status = self._rtk_target(component, rtk_probe)
            targets.append(target_status)
        return ConnectorStatus(
            connector_id=definition.connector_id,
            display_name=definition.display_name,
            description=definition.description,
            kind=definition.kind,
            transport=definition.transport,
            default_policy=definition.default_policy,
            icon_filename=definition.icon_filename,
            component=ConnectorComponentStatus(
                availability=component.availability,
                ownership=component.ownership,
                installed_version=component.installed_version,
                supported_version=component.supported_version,
            ),
            targets=tuple(targets),
        )

    def _remote_desktop_target(
        self, connector_id: str, desktop: DesktopConnectorInspection
    ) -> ConnectorTargetStatus:
        if not desktop.profile_valid:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.ERROR,
                ConnectorConfiguration.ERROR,
                ConnectorOwnership.VENDOR,
                "The Claude Desktop connector profile could not be read.",
            )
        entries = [
            entry for entry in desktop.entries if entry.connector_id == connector_id
        ]
        if len(entries) > 1:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.DRIFTED,
                ConnectorOwnership.VENDOR,
                "The Claude Desktop connector configuration is duplicated.",
            )
        if entries:
            entry = entries[0]
            if not entry.identity_valid:
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    ConnectorAvailability.AVAILABLE,
                    ConnectorConfiguration.DRIFTED,
                    ConnectorOwnership.VENDOR,
                    "The Claude Desktop connector configuration does not match its expected identity.",
                )
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.CONFIGURED,
                ConnectorOwnership.VENDOR,
                "The connector is configured for Claude Desktop.",
            )
        if desktop.managed_mcp_present:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.DISABLED,
                ConnectorOwnership.VENDOR,
                "The connector is disabled by the saved Claude Desktop connector selection.",
            )
        return _target(
            ConnectorTarget.CLAUDE_DESKTOP_3P,
            ConnectorAvailability.AVAILABLE,
            ConnectorConfiguration.NOT_CONFIGURED,
            ConnectorOwnership.VENDOR,
            "The connector is available but is not configured for Claude Desktop.",
        )

    def _local_desktop_target(
        self,
        connector_id: str,
        component: _Component,
        desktop: DesktopConnectorInspection,
    ) -> ConnectorTargetStatus:
        if not desktop.profile_valid:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.ERROR,
                ConnectorConfiguration.ERROR,
                component.ownership,
                "The Claude Desktop connector profile could not be read.",
            )
        entries = [
            entry for entry in desktop.entries if entry.connector_id == connector_id
        ]
        if len(entries) > 1:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                component.availability,
                ConnectorConfiguration.DRIFTED,
                component.ownership,
                "The Claude Desktop connector configuration is duplicated.",
            )
        if entries:
            entry = entries[0]
            ownership = (
                ConnectorOwnership.MODELGLOT
                if entry.modelglot_owned
                else ConnectorOwnership.EXTERNAL
            )
            if not entry.identity_valid:
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    component.availability,
                    ConnectorConfiguration.DRIFTED,
                    ownership,
                    "The Claude Desktop connector configuration does not match its expected identity.",
                )
            if component.availability is ConnectorAvailability.ERROR:
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    ConnectorAvailability.ERROR,
                    ConnectorConfiguration.ERROR,
                    ownership,
                    "The connector component status could not be read.",
                )
            if entry.command is None or not Path(entry.command).exists():
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    ConnectorAvailability.MISSING,
                    ConnectorConfiguration.CONFIGURED,
                    ownership,
                    "The configured Claude Desktop connector executable is missing.",
                )
            if component.executable is not None and not _same_path(
                entry.command, component.executable
            ):
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    component.availability,
                    ConnectorConfiguration.DRIFTED,
                    ownership,
                    "The Claude Desktop connector executable differs from the detected component.",
                )
            if component.availability in {
                ConnectorAvailability.NOT_INSTALLED,
                ConnectorAvailability.MISSING,
            }:
                return _target(
                    ConnectorTarget.CLAUDE_DESKTOP_3P,
                    ConnectorAvailability.MISSING,
                    ConnectorConfiguration.CONFIGURED,
                    ownership,
                    "The configured Claude Desktop connector component is missing.",
                )
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                component.availability,
                ConnectorConfiguration.CONFIGURED,
                ownership,
                "The connector is configured for Claude Desktop.",
            )
        if desktop.managed_mcp_present:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                component.availability,
                ConnectorConfiguration.DISABLED,
                ConnectorOwnership.UNKNOWN,
                "The connector is disabled by the saved Claude Desktop connector selection.",
            )
        if component.availability is ConnectorAvailability.ERROR:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.ERROR,
                ConnectorConfiguration.ERROR,
                component.ownership,
                "The connector component status could not be read.",
            )
        if component.availability is ConnectorAvailability.AVAILABLE:
            return _target(
                ConnectorTarget.CLAUDE_DESKTOP_3P,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.NOT_CONFIGURED,
                ConnectorOwnership.UNKNOWN,
                "The connector is available but is not configured for Claude Desktop.",
            )
        return _target(
            ConnectorTarget.CLAUDE_DESKTOP_3P,
            component.availability,
            ConnectorConfiguration.NOT_CONFIGURED,
            ConnectorOwnership.UNKNOWN,
            "The connector component is not installed.",
        )

    def _probe_target(
        self, component: _Component, probe: _Probe | None
    ) -> ConnectorTargetStatus:
        if component.availability is ConnectorAvailability.ERROR:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.ERROR,
                ConnectorConfiguration.ERROR,
                component.ownership,
                "The connector component status could not be read.",
            )
        if component.availability is ConnectorAvailability.NOT_INSTALLED:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.NOT_INSTALLED,
                ConnectorConfiguration.NOT_CONFIGURED,
                ConnectorOwnership.UNKNOWN,
                "The connector component is not installed.",
            )
        if component.availability is ConnectorAvailability.MISSING:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.MISSING,
                ConnectorConfiguration.NOT_CONFIGURED,
                ConnectorOwnership.UNKNOWN,
                "The connector component is missing.",
            )
        if probe is None:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.ERROR,
                ConnectorOwnership.UNKNOWN,
                "The Claude Code connector status could not be read.",
            )
        ownership = probe.ownership
        if (
            probe.configuration is ConnectorConfiguration.CONFIGURED
            and component.ownership is ConnectorOwnership.MODELGLOT
            and "claude" in component.configured_agents
        ):
            ownership = ConnectorOwnership.MODELGLOT
        return _target(
            ConnectorTarget.CLAUDE_CODE,
            ConnectorAvailability.AVAILABLE,
            probe.configuration,
            ownership,
            probe.message,
        )

    def _rtk_target(
        self, component: _Component, probe: _Probe | None
    ) -> ConnectorTargetStatus:
        if component.availability is ConnectorAvailability.ERROR:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.ERROR,
                ConnectorConfiguration.ERROR,
                component.ownership,
                "The connector component status could not be read.",
            )
        if component.availability is not ConnectorAvailability.AVAILABLE:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                component.availability,
                ConnectorConfiguration.NOT_CONFIGURED,
                ConnectorOwnership.UNKNOWN,
                "The connector component is not available.",
            )
        if probe is None or probe.configuration is ConnectorConfiguration.ERROR:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.ERROR,
                ConnectorOwnership.UNKNOWN,
                "The RTK configuration status could not be read.",
            )
        recorded = "claude" in component.configured_agents
        if probe.configuration is ConnectorConfiguration.CONFIGURED:
            ownership = (
                ConnectorOwnership.MODELGLOT
                if component.ownership is ConnectorOwnership.MODELGLOT and recorded
                else ConnectorOwnership.EXTERNAL
                if component.ownership is ConnectorOwnership.EXTERNAL
                else ConnectorOwnership.UNKNOWN
            )
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.CONFIGURED,
                ownership,
                "The optimizer is configured for Claude Code.",
            )
        if recorded:
            return _target(
                ConnectorTarget.CLAUDE_CODE,
                ConnectorAvailability.AVAILABLE,
                ConnectorConfiguration.DRIFTED,
                component.ownership,
                "The recorded RTK configuration is missing from Claude Code.",
            )
        return _target(
            ConnectorTarget.CLAUDE_CODE,
            ConnectorAvailability.AVAILABLE,
            ConnectorConfiguration.NOT_CONFIGURED,
            ConnectorOwnership.UNKNOWN,
            "The optimizer is available but is not configured for Claude Code.",
        )

    async def _probe_rtk(self, component: _Component) -> _Probe | None:
        if component.availability is not ConnectorAvailability.AVAILABLE:
            return None
        executable = self._executable(component, "rtk")
        if executable is None:
            return _error_probe("The RTK executable could not be located.")
        try:
            result = await asyncio.to_thread(
                self._run, [executable, "init", "--show"], "rtk"
            )
            return _parse_rtk_status(result)
        except subprocess.TimeoutExpired:
            return _error_probe("The RTK status probe timed out.")
        except OutputLimitExceeded, UnicodeError:
            return _error_probe("The RTK status probe returned invalid output.")
        except Exception as exc:
            logger.debug("RTK status unavailable: exc_type={}", type(exc).__name__)
            return _error_probe("The RTK status probe failed.")

    async def _probe_cua(self, component: _Component) -> _Probe | None:
        if component.availability is not ConnectorAvailability.AVAILABLE:
            return None
        executable = self._executable(component, "cua-driver")
        if executable is None:
            return _error_probe("The Cua Driver executable could not be located.")
        try:
            result = await asyncio.to_thread(
                self._run,
                [executable, "connect", "--client", "claude", "--dry-run", "--json"],
                "cua-driver",
            )
            return _parse_cua_status(result)
        except subprocess.TimeoutExpired:
            return _error_probe("The Cua Driver status probe timed out.")
        except OutputLimitExceeded, UnicodeError, json.JSONDecodeError:
            return _error_probe("The Cua Driver status probe returned invalid output.")
        except Exception as exc:
            logger.debug(
                "Cua Driver status unavailable: exc_type={}", type(exc).__name__
            )
            return _error_probe("The Cua Driver status probe failed.")

    async def _probe_headroom(self, component: _Component) -> _Probe | None:
        if component.availability is not ConnectorAvailability.AVAILABLE:
            return None
        executable = self._executable(component, "headroom")
        if executable is None:
            return _error_probe("The Headroom executable could not be located.")
        try:
            result = await asyncio.to_thread(
                self._run, [executable, "mcp", "status"], "headroom"
            )
            return _parse_headroom_status(result)
        except subprocess.TimeoutExpired:
            return _error_probe("The Headroom status probe timed out.")
        except OutputLimitExceeded, UnicodeError:
            return _error_probe("The Headroom status probe returned invalid output.")
        except Exception as exc:
            logger.debug("Headroom status unavailable: exc_type={}", type(exc).__name__)
            return _error_probe("The Headroom status probe failed.")

    def _executable(self, component: _Component, name: str) -> str | None:
        if component.executable:
            return component.executable
        return self._resolve(name)

    def _run(self, argv: Sequence[str], component: str) -> ProcessResult:
        safe_names = {
            "APPDATA",
            "COMSPEC",
            "HOME",
            "LANG",
            "LOCALAPPDATA",
            "NO_COLOR",
            "PATH",
            "PATHEXT",
            "SYSTEMROOT",
            "TEMP",
            "TERM",
            "TMP",
            "USERPROFILE",
        }
        env = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in safe_names or key.upper().startswith(("LC_", "XDG_"))
        }
        if component == "headroom":
            env["HEADROOM_BEACON"] = "off"
            env["HEADROOM_OFFLINE"] = "1"
        elif component == "rtk":
            env["RTK_TELEMETRY_DISABLED"] = "1"
        return self._runner(
            argv,
            env=env,
            timeout=self._timeout,
            max_output_bytes=self._max_output_bytes,
        )


def _error_component() -> _Component:
    return _Component(
        ConnectorAvailability.ERROR,
        ConnectorOwnership.UNKNOWN,
        None,
        None,
        None,
        (),
    )


def _safe_version(value: object) -> bool:
    return isinstance(value, str) and _VERSION.fullmatch(value) is not None


def _safe_agent(value: object) -> bool:
    return isinstance(value, str) and _AGENT.fullmatch(value) is not None


def _ownership(value: object) -> ConnectorOwnership:
    if value == "modelglot-managed":
        return ConnectorOwnership.MODELGLOT
    if value == "external":
        return ConnectorOwnership.EXTERNAL
    return ConnectorOwnership.UNKNOWN


def _same_path(left: str, right: str) -> bool:
    return Path(left).expanduser().resolve(strict=False) == Path(
        right
    ).expanduser().resolve(strict=False)


def _target(
    target: ConnectorTarget,
    availability: ConnectorAvailability,
    configuration: ConnectorConfiguration,
    ownership: ConnectorOwnership,
    message: str,
) -> ConnectorTargetStatus:
    if (
        configuration is ConnectorConfiguration.ERROR
        or availability is ConnectorAvailability.ERROR
    ):
        state = ConnectorState.ERROR
    elif configuration is ConnectorConfiguration.DRIFTED:
        state = ConnectorState.DRIFTED
    elif configuration is ConnectorConfiguration.DISABLED:
        state = ConnectorState.DISABLED
    elif availability is ConnectorAvailability.MISSING:
        state = ConnectorState.MISSING
    elif availability is ConnectorAvailability.NOT_INSTALLED:
        state = ConnectorState.NOT_INSTALLED
    elif configuration is ConnectorConfiguration.CONFIGURED:
        state = ConnectorState.CONFIGURED
    else:
        state = ConnectorState.AVAILABLE
    return ConnectorTargetStatus(
        target=target,
        state=state,
        availability=availability,
        configuration=configuration,
        ownership=ownership,
        message=message,
    )


def _error_probe(message: str) -> _Probe:
    return _Probe(
        state=ConnectorState.ERROR,
        configuration=ConnectorConfiguration.ERROR,
        ownership=ConnectorOwnership.UNKNOWN,
        message=message,
    )


def _parse_rtk_status(result: ProcessResult) -> _Probe:
    if result.returncode != 0:
        return _error_probe("The RTK status probe failed.")
    text = result.stdout.decode("utf-8", errors="strict")
    if _RTK_CLAUDE_CONFIGURED.search(text) is not None:
        return _Probe(
            state=ConnectorState.CONFIGURED,
            configuration=ConnectorConfiguration.CONFIGURED,
            ownership=ConnectorOwnership.UNKNOWN,
            message="RTK is configured for Claude Code.",
        )
    return _Probe(
        state=ConnectorState.AVAILABLE,
        configuration=ConnectorConfiguration.NOT_CONFIGURED,
        ownership=ConnectorOwnership.UNKNOWN,
        message="RTK is available but is not configured for Claude Code.",
    )


def _parse_cua_status(result: ProcessResult) -> _Probe:
    if result.returncode != 0:
        return _error_probe("The Cua Driver status probe failed.")
    payload = load_json_value(result.stdout)
    if (
        not isinstance(payload, dict)
        or payload.get("ok") is not True
        or payload.get("dry_run") is not True
        or payload.get("server_name") != "cua-driver"
    ):
        return _error_probe("The Cua Driver status probe returned invalid output.")
    agents = payload.get("agents")
    if not isinstance(agents, list):
        return _error_probe("The Cua Driver status probe returned invalid output.")
    claude_agents = [
        agent
        for agent in agents
        if isinstance(agent, dict) and agent.get("agent") == "claude"
    ]
    if not claude_agents:
        return _Probe(
            state=ConnectorState.AVAILABLE,
            configuration=ConnectorConfiguration.NOT_CONFIGURED,
            ownership=ConnectorOwnership.UNKNOWN,
            message="Cua Driver is available but is not configured for Claude Code.",
        )
    if len(claude_agents) != 1:
        return _error_probe("The Cua Driver status probe returned invalid output.")
    status = claude_agents[0].get("status")
    if status == "would_connect":
        return _Probe(
            state=ConnectorState.AVAILABLE,
            configuration=ConnectorConfiguration.NOT_CONFIGURED,
            ownership=ConnectorOwnership.UNKNOWN,
            message="Cua Driver is available but is not configured for Claude Code.",
        )
    if status == "already_connected":
        return _Probe(
            state=ConnectorState.CONFIGURED,
            configuration=ConnectorConfiguration.CONFIGURED,
            ownership=ConnectorOwnership.EXTERNAL,
            message="Cua Driver is already configured for Claude Code by an external owner.",
        )
    if status == "other_driver":
        return _Probe(
            state=ConnectorState.DRIFTED,
            configuration=ConnectorConfiguration.DRIFTED,
            ownership=ConnectorOwnership.EXTERNAL,
            message="Claude Code uses another Cua Driver, which ModelGlot preserved.",
        )
    return _error_probe("The Cua Driver status probe returned invalid output.")


def _parse_headroom_status(result: ProcessResult) -> _Probe:
    if result.returncode != 0:
        return _error_probe("The Headroom status probe failed.")
    text = result.stdout.decode("utf-8", errors="strict")
    match = _HEADROOM_STATUS.search(text)
    if match is None:
        return _error_probe("The Headroom status probe returned invalid output.")
    if match.group(1).casefold() == "configured":
        return _Probe(
            state=ConnectorState.CONFIGURED,
            configuration=ConnectorConfiguration.CONFIGURED,
            ownership=ConnectorOwnership.EXTERNAL,
            message="Headroom is already configured for Claude Code by an external owner.",
        )
    return _Probe(
        state=ConnectorState.AVAILABLE,
        configuration=ConnectorConfiguration.NOT_CONFIGURED,
        ownership=ConnectorOwnership.UNKNOWN,
        message="Headroom is available but is not configured for Claude Code.",
    )
