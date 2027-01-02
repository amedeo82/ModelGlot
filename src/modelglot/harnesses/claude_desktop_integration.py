"""Manage ModelGlot's own saved Claude Desktop gateway configuration."""

import getpass
import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from modelglot.config.server_urls import same_proxy_url
from modelglot.core.json_types import JsonObject
from modelglot.harnesses.config_file import atomic_write_text, decode_json

_IDENTITY = "https://github.com/amedeo82/ModelGlot/integrations/claude-desktop"
MODELGLOT_ID = str(uuid5(NAMESPACE_URL, _IDENTITY))
DEFAULT_ID = str(uuid5(NAMESPACE_URL, _IDENTITY + "/default"))
_VIEW_HEADER = "X-ModelGlot-Model-View"
_KEY = "inferenceGatewayApiKey"
# Desktop may encrypt the key in place, so ModelGlot can no longer compare it.
_SEALED_PREFIX = "__sealed__:"
_OFFICIAL_MARKETPLACES: tuple[tuple[str, str], ...] = (
    ("anthropics/claude-plugins-official", "claude-plugins-official"),
    ("anthropics/knowledge-work-plugins", "knowledge-work-plugins"),
    ("anthropics/financial-services", "claude-for-financial-services"),
    ("anthropics/claude-for-legal", "claude-for-legal"),
    ("anthropics/life-sciences", "life-sciences"),
)
_COMPOSIO_NAME = "ModelGlot Composio"
_MICROSOFT_REMOTE_NAME = "ModelGlot Microsoft 365 Remote"
_MICROSOFT_LOCAL_NAME = "ModelGlot Microsoft 365 Local"
_CUA_DRIVER_NAME = "ModelGlot Cua Driver"
_HEADROOM_NAME = "ModelGlot Headroom"
_LOCAL_MCP_NAMES = frozenset({_CUA_DRIVER_NAME, _HEADROOM_NAME})
_MANAGED_MCP_NAMES = (
    frozenset({_COMPOSIO_NAME, _MICROSOFT_REMOTE_NAME, _MICROSOFT_LOCAL_NAME})
    | _LOCAL_MCP_NAMES
)
_COMPOSIO_URL = "https://connect.composio.dev/mcp"
_MICROSOFT_REMOTE_URL = "https://microsoft365.mcp.claude.com/mcp"
_CUA_DRIVER_TOOL_POLICY: JsonObject = {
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
_LEGACY_CUA_DRIVER_TOOL_POLICIES: tuple[JsonObject, ...] = ({"*": "ask"},)


@dataclass(frozen=True)
class ManagedMcpOptions:
    composio: bool = False
    microsoft365: bool = False
    cua_driver: bool = False
    headroom: bool = False
    cua_driver_command: Path | None = None
    headroom_command: Path | None = None
    preserve_composio: bool = False
    preserve_microsoft365: bool = False
    preserve_cua_driver: bool = False
    preserve_headroom: bool = False


@dataclass(frozen=True)
class _ManagedMcpPlan:
    templates: tuple[JsonObject, ...]
    preserved: frozenset[str]
    expected_commands: tuple[tuple[str, str], ...]


class ManagedDesktopError(ValueError):
    """Local configuration cannot override an organization policy."""


class ManagedMcpExecutableError(ValueError):
    """A selected local connector executable is unavailable."""


class ManagedMcpValidationError(ValueError):
    """A selected local connector did not complete its MCP validation."""


class PendingDisconnectError(ValueError):
    """A new connection must wait for the requested removal to finish."""


class PendingMigrationError(ValueError):
    """Desktop must move its legacy Windows data before ModelGlot creates the new root."""


def config_root() -> Path:
    home = Path.home()
    if sys.platform == "win32":
        parent = Path(os.environ.get("LOCALAPPDATA") or home / "AppData/Local")
    elif sys.platform == "darwin":
        parent = home / "Library/Application Support"
    else:
        parent = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        if not parent.is_absolute():
            parent = home / ".config"
    return parent / "Claude-3p"


def legacy_windows_root() -> Path | None:
    appdata = os.environ.get("APPDATA")
    return Path(appdata) / "Claude-3p" if appdata else None


def _check_pending_migration(root: Path) -> None:
    if sys.platform != "win32":
        return
    try:
        root.stat()
    except FileNotFoundError:
        pass
    else:
        return
    legacy = legacy_windows_root()
    if legacy is not None:
        try:
            legacy.stat()
        except FileNotFoundError:
            return
        raise PendingMigrationError


def check_unmanaged() -> None:
    """Conservatively leave managed installations to their administrator."""
    try:
        if sys.platform == "win32":
            import winreg

            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Policies\Claude") as key:
                        if winreg.QueryInfoKey(key)[1]:
                            raise ManagedDesktopError
                except FileNotFoundError:
                    pass
        else:
            candidates = (
                [
                    Path(
                        "/Library/Managed Preferences/com.anthropic.claudefordesktop.plist"
                    ),
                    Path("/Library/Managed Preferences")
                    / getpass.getuser()
                    / "com.anthropic.claudefordesktop.plist",
                ]
                if sys.platform == "darwin"
                else [Path("/etc/claude-desktop/managed-settings.json")]
            )
            for path in candidates:
                try:
                    path.stat()
                except FileNotFoundError:
                    continue
                raise ManagedDesktopError
    except OSError:
        raise ManagedDesktopError from None


def _read(path: Path) -> JsonObject | None:
    try:
        value = decode_json(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    if not isinstance(value, dict):
        raise ValueError("Desktop settings must be objects")
    return cast(JsonObject, value)


def _write(path: Path, value: JsonObject) -> bool:
    if _read(path) == value:
        return False
    atomic_write_text(path, json.dumps(value, indent=2, allow_nan=False) + "\n")
    return True


def _headers(profile: JsonObject) -> dict[str, str]:
    value = profile.get("inferenceCustomHeaders", {})
    if not isinstance(value, dict) or any(
        not isinstance(k, str) or not isinstance(v, str) for k, v in value.items()
    ):
        raise ValueError("Invalid Desktop custom headers")
    return cast(dict[str, str], value)


def _owned(profile: JsonObject) -> bool:
    return profile.get("inferenceProvider") == "gateway" and any(
        key.lower() == _VIEW_HEADER.lower() and value == "claude-desktop"
        for key, value in _headers(profile).items()
    )


@dataclass
class _Library:
    root: Path
    metadata: JsonObject | None
    entries: list[JsonObject]
    profile: JsonObject | None
    mode: JsonObject

    def file(self, name: str) -> Path:
        return (self.root / name).resolve()

    @property
    def profile_path(self) -> Path:
        return self.file(f"configLibrary/{MODELGLOT_ID}.json")

    @property
    def metadata_path(self) -> Path:
        return self.file("configLibrary/_meta.json")

    @property
    def mode_path(self) -> Path:
        return self.file("claude_desktop_config.json")

    @property
    def default_path(self) -> Path:
        return self.file(f"configLibrary/{DEFAULT_ID}.json")

    @property
    def selected(self) -> bool:
        return (
            self.metadata is not None and self.metadata.get("appliedId") == MODELGLOT_ID
        )

    @property
    def active(self) -> bool:
        return (
            self.selected
            and self.mode.get("deploymentMode") == "3p"
            and self.metadata is not None
            and not self.metadata.get("hybridPointer")
        )

    def paths(self) -> JsonObject:
        result: JsonObject = {
            "desktop_profile": str(self.profile_path),
            "desktop_library": str(self.metadata_path),
            "desktop_settings": str(self.mode_path),
        }
        if not self.entries or self.selected:
            result["default_profile"] = str(self.default_path)
        return result

    def validate_default(self) -> None:
        if _read(self.default_path) not in (None, {}):
            raise ValueError("Reserved Default configuration is already used")

    def ensure_default(self) -> JsonObject:
        self.validate_default()
        _write(self.default_path, {})
        return {"id": DEFAULT_ID, "name": "Default"}


def _load(root: Path) -> _Library:
    check_unmanaged()
    library = _Library(root.resolve(), None, [], None, {})
    library.metadata = _read(library.metadata_path)
    library.profile = _read(library.profile_path)
    library.mode = _read(library.mode_path) or {}
    if library.metadata is not None:
        entries = library.metadata.get("entries")
        if not isinstance(entries, list) or not entries:
            raise ValueError("Invalid Desktop configuration library")
        ids: set[str] = set()
        for entry in entries:
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("id"), str)
                or not isinstance(entry.get("name"), str)
            ):
                raise ValueError("Invalid Desktop entry")
            entry_id = entry["id"]
            if not re.fullmatch(r"[a-f0-9-]{36}", entry_id) or entry_id in ids:
                raise ValueError("Invalid or duplicate Desktop entry ID")
            if entry_id == MODELGLOT_ID and entry["name"] != "ModelGlot":
                raise ValueError("ModelGlot profile ID is already used")
            ids.add(entry_id)
        applied_id = library.metadata.get("appliedId")
        if not isinstance(applied_id, str) or applied_id not in ids:
            raise ValueError("Invalid Desktop active entry")
        library.entries = cast(list[JsonObject], entries)
    if library.profile is not None:
        _headers(library.profile)
        registered = any(entry["id"] == MODELGLOT_ID for entry in library.entries)
        if library.profile.get("inferenceProvider") != "gateway" or (
            not registered and not _owned(library.profile)
        ):
            raise ValueError("ModelGlot profile ID is already used")
    return library


def _values(url: str, token: str) -> JsonObject:
    parsed = urlsplit(url)
    if (
        not token
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Invalid Desktop gateway")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        raise ValueError("Desktop requires a loopback HTTP or HTTPS gateway")
    return {
        "inferenceProvider": "gateway",
        "inferenceGatewayBaseUrl": url.rstrip("/"),
        "inferenceCredentialKind": "static",
        "inferenceGatewayApiKey": token,
        "inferenceGatewayAuthScheme": "bearer",
        "modelDiscoveryEnabled": True,
        "modelPrefer1mContext": True,
        "isDesktopExtensionEnabled": True,
    }


def _token_path(disconnect_path: Path) -> Path:
    """Return where ModelGlot remembers which token it last gave Desktop."""
    return disconnect_path.with_name("claude-desktop-token.json")


def _fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _remembered(token_path: Path, token: str) -> bool:
    try:
        return _read(token_path) == {"sha256": _fingerprint(token)}
    except ValueError:
        return False


def _remember(token_path: Path, token: str) -> None:
    if not _remembered(token_path, token):
        value = {"sha256": _fingerprint(token)}
        atomic_write_text(token_path, json.dumps(value, indent=2) + "\n")


def _sealed_current(profile: JsonObject, token: str, token_path: Path) -> bool:
    """Return whether the stored key is Desktop's sealed copy of ``token``."""
    stored = profile.get(_KEY)
    return (
        isinstance(stored, str)
        and stored.startswith(_SEALED_PREFIX)
        and _remembered(token_path, token)
    )


def _microsoft365_template() -> JsonObject:
    return {
        "name": _MICROSOFT_REMOTE_NAME,
        "url": _MICROSOFT_REMOTE_URL,
        "transport": "http",
        "oauth": True,
    }


def _absolute_executable(
    command: Path,
    display_name: str,
    expected_names: frozenset[str],
) -> str:
    expanded = command.expanduser()
    if not expanded.is_absolute():
        raise ValueError(f"{display_name} command must be an absolute path")
    executable = expanded.absolute()
    if executable.name.lower() not in expected_names:
        raise ValueError(f"{display_name} command does not match the managed component")
    if not executable.is_file():
        raise ManagedMcpExecutableError(
            f"{display_name} is not available. Install it before enabling the "
            "Claude Desktop connector."
        )
    return str(executable)


def build_cua_driver_entry(command: Path) -> JsonObject:
    """Build the fixed Cua Driver STDIO entry for Claude Desktop."""

    return {
        "name": _CUA_DRIVER_NAME,
        "transport": "stdio",
        "command": _absolute_executable(
            command,
            "Cua Driver",
            frozenset({"cua-driver", "cua-driver.exe"}),
        ),
        "args": ["mcp"],
        "toolPolicy": dict(_CUA_DRIVER_TOOL_POLICY),
    }


def build_headroom_entry(command: Path) -> JsonObject:
    """Build the privacy-bounded Headroom STDIO entry for Claude Desktop."""

    return {
        "name": _HEADROOM_NAME,
        "transport": "stdio",
        "command": _absolute_executable(
            command,
            "Headroom",
            frozenset({"headroom", "headroom.exe"}),
        ),
        "args": ["mcp", "serve"],
        "env": {
            "HEADROOM_BEACON": "off",
            "HEADROOM_OFFLINE": "1",
        },
    }


def _managed_mcp_plan(options: ManagedMcpOptions | None) -> _ManagedMcpPlan | None:
    if options is None:
        return None
    templates: list[JsonObject] = []
    preserved: set[str] = set()
    expected_commands: list[tuple[str, str]] = []
    if options.preserve_composio:
        preserved.add(_COMPOSIO_NAME)
    elif options.composio:
        templates.append(
            {
                "name": _COMPOSIO_NAME,
                "transport": "http",
                "url": _COMPOSIO_URL,
                "oauth": True,
                "toolPolicy": {
                    "COMPOSIO_SEARCH_TOOLS": "allow",
                    "COMPOSIO_GET_TOOL_SCHEMAS": "allow",
                    "COMPOSIO_WAIT_FOR_CONNECTIONS": "allow",
                    "COMPOSIO_MULTI_EXECUTE_TOOL": "ask",
                    "COMPOSIO_MANAGE_CONNECTIONS": "ask",
                    "COMPOSIO_REMOTE_WORKBENCH": "blocked",
                    "COMPOSIO_REMOTE_BASH_TOOL": "blocked",
                },
            }
        )
    if options.preserve_microsoft365:
        preserved.add(_MICROSOFT_REMOTE_NAME)
        preserved.add(_MICROSOFT_LOCAL_NAME)
    elif options.microsoft365:
        templates.append(_microsoft365_template())
    if options.preserve_cua_driver:
        preserved.add(_CUA_DRIVER_NAME)
    elif options.cua_driver:
        if options.cua_driver_command is None:
            raise ManagedMcpExecutableError(
                "Cua Driver is not available. Install it before enabling the "
                "Claude Desktop connector."
            )
        templates.append(build_cua_driver_entry(options.cua_driver_command))
    elif options.cua_driver_command is not None:
        expected_commands.append(
            (_CUA_DRIVER_NAME, str(options.cua_driver_command.absolute()))
        )
    if options.preserve_headroom:
        preserved.add(_HEADROOM_NAME)
    elif options.headroom:
        if options.headroom_command is None:
            raise ManagedMcpExecutableError(
                "Headroom is not available. Install it before enabling the "
                "Claude Desktop connector."
            )
        templates.append(build_headroom_entry(options.headroom_command))
    elif options.headroom_command is not None:
        expected_commands.append(
            (_HEADROOM_NAME, str(options.headroom_command.absolute()))
        )
    return _ManagedMcpPlan(
        tuple(templates),
        frozenset(preserved),
        tuple(expected_commands),
    )


def _managed_mcp_entries(profile: JsonObject) -> list[JsonObject]:
    value = profile.get("managedMcpServers", [])
    if not isinstance(value, list):
        raise ValueError("Invalid Desktop managed MCP servers")
    entries: list[JsonObject] = []
    names: set[str] = set()
    for entry in value:
        if not isinstance(entry, dict):
            raise ValueError("Invalid Desktop managed MCP server")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Invalid or duplicate Desktop managed MCP server name")
        names.add(name)
        entries.append(cast(JsonObject, entry))
    return entries


def _local_mcp_shape_matches(entry: JsonObject, name: str) -> bool:
    if entry.get("transport") != "stdio":
        return False
    command = entry.get("command")
    if not isinstance(command, str) or not Path(command).is_absolute():
        return False
    executable = Path(command).name.lower()
    args = entry.get("args")
    if "url" in entry or "oauth" in entry:
        return False
    if name == _CUA_DRIVER_NAME:
        return (
            executable in {"cua-driver", "cua-driver.exe"}
            and args == ["mcp"]
            and entry.get("env") is None
        )
    if name == _HEADROOM_NAME:
        return (
            executable in {"headroom", "headroom.exe"}
            and args == ["mcp", "serve"]
            and entry.get("env") == {"HEADROOM_BEACON": "off", "HEADROOM_OFFLINE": "1"}
        )
    return False


def _cua_driver_policy_is_managed(policy: object) -> bool:
    return (
        policy == _CUA_DRIVER_TOOL_POLICY or policy in _LEGACY_CUA_DRIVER_TOOL_POLICIES
    )


def _local_mcp_identity_matches(entry: JsonObject, name: str) -> bool:
    if not _local_mcp_shape_matches(entry, name):
        return False
    if name == _CUA_DRIVER_NAME:
        return _cua_driver_policy_is_managed(entry.get("toolPolicy"))
    return True


def _managed_mcp_identity_matches(entry: JsonObject, name: str) -> bool:
    if name == _COMPOSIO_NAME:
        return entry.get("transport") == "http" and entry.get("url") == _COMPOSIO_URL
    if name == _MICROSOFT_REMOTE_NAME:
        return (
            entry.get("transport") == "http"
            and entry.get("url") == _MICROSOFT_REMOTE_URL
        )
    if name == _MICROSOFT_LOCAL_NAME:
        return (
            entry.get("server") == "microsoft365"
            and "transport" not in entry
            and "url" not in entry
            and "command" not in entry
        )
    if name in _LOCAL_MCP_NAMES:
        return _local_mcp_identity_matches(entry, name)
    return True


def _validated_managed_mcp_entries(profile: JsonObject) -> list[JsonObject]:
    entries = _managed_mcp_entries(profile)
    if any(
        entry["name"] in _MANAGED_MCP_NAMES
        and not (
            _managed_mcp_identity_matches(entry, entry["name"])
            or (
                entry["name"] in _LOCAL_MCP_NAMES
                and _local_mcp_shape_matches(entry, entry["name"])
            )
        )
        for entry in entries
    ):
        raise ValueError("ModelGlot managed MCP server name is already used")
    return entries


def _managed_mcp_for_profile(
    profile: JsonObject, plan: _ManagedMcpPlan | None
) -> _ManagedMcpPlan | None:
    # Migrate profiles that predate connector provisioning. An existing array,
    # including an explicit empty one, preserves the user's connector choices.
    if plan is None and "managedMcpServers" not in profile:
        return _managed_mcp_plan(ManagedMcpOptions(composio=True))
    return plan


def _managed_mcp_current(profile: JsonObject, plan: _ManagedMcpPlan | None) -> bool:
    if plan is None:
        return True
    try:
        entries = _validated_managed_mcp_entries(profile)
    except ValueError:
        return False
    desired = {entry["name"]: entry for entry in plan.templates}
    preserved = plan.preserved
    for entry in entries:
        name = cast(str, entry["name"])
        if name not in _MANAGED_MCP_NAMES or name in preserved:
            continue
        if desired.get(name) != entry:
            return False
    for name, desired_entry in desired.items():
        matching = [entry for entry in entries if entry["name"] == name]
        if matching != [desired_entry]:
            return False
    return True


def _ensure_managed_mcp_servers(
    profile: JsonObject, plan: _ManagedMcpPlan | None
) -> None:
    if plan is None:
        return
    entries = _validated_managed_mcp_entries(profile)
    desired = {entry["name"]: entry for entry in plan.templates}
    expected_commands = dict(plan.expected_commands)
    for entry in entries:
        name = cast(str, entry["name"])
        expected = expected_commands.get(name)
        if expected is not None and entry.get("command") != expected:
            raise ValueError(
                "The Claude Desktop connector identity no longer matches the "
                "managed component"
            )
        replacement = desired.get(name)
        if name in _LOCAL_MCP_NAMES:
            if replacement is not None:
                if entry.get("command") != replacement.get("command"):
                    raise ValueError(
                        "The Claude Desktop connector identity no longer matches "
                        "the managed component"
                    )
            elif not _local_mcp_identity_matches(entry, name):
                raise ValueError(
                    "The Claude Desktop connector identity no longer matches "
                    "the managed component"
                )
    merged: list[JsonObject] = []
    present: set[str] = set()
    for entry in entries:
        name = cast(str, entry["name"])
        if name not in _MANAGED_MCP_NAMES:
            merged.append(entry)
            continue
        if name in plan.preserved:
            merged.append(entry)
            continue
        replacement = desired.get(name)
        if replacement is not None:
            merged.append(replacement)
            present.add(name)
    for template in plan.templates:
        name = template["name"]
        if name not in present:
            merged.append(template)
    profile["managedMcpServers"] = merged


def _connectors_status(profile: JsonObject | None) -> JsonObject:
    status: JsonObject = {
        "composio": {"enabled": False},
        "microsoft_365": {"mode": "disabled"},
        "cua_driver": {"enabled": False, "state": "disabled"},
        "headroom": {"enabled": False, "state": "disabled"},
        "configuration_error": False,
    }
    if profile is None:
        return status
    try:
        entries = _managed_mcp_entries(profile)
    except ValueError:
        status["configuration_error"] = True
        return status
    microsoft = cast(dict[str, object], status["microsoft_365"])
    for entry in entries:
        name = cast(str, entry["name"])
        if name == _COMPOSIO_NAME:
            cast(dict[str, object], status["composio"])["enabled"] = True
            if not _managed_mcp_identity_matches(entry, name):
                status["configuration_error"] = True
            continue
        if name == _MICROSOFT_REMOTE_NAME:
            if microsoft["mode"] != "disabled":
                status["configuration_error"] = True
                continue
            microsoft["mode"] = "remote"
            if not _managed_mcp_identity_matches(entry, name):
                status["configuration_error"] = True
            continue
        if name == _MICROSOFT_LOCAL_NAME:
            if not _managed_mcp_identity_matches(entry, name):
                status["configuration_error"] = True
            continue
        if name == _CUA_DRIVER_NAME:
            cua = cast(dict[str, object], status["cua_driver"])
            cua["enabled"] = True
            if not _managed_mcp_identity_matches(entry, name):
                cua["state"] = "drifted"
                continue
            command = entry.get("command")
            cua["state"] = (
                "missing"
                if isinstance(command, str) and not Path(command).is_file()
                else "configured"
            )
            continue
        if name == _HEADROOM_NAME:
            headroom = cast(dict[str, object], status["headroom"])
            headroom["enabled"] = True
            if not _managed_mcp_identity_matches(entry, name):
                headroom["state"] = "drifted"
                continue
            command = entry.get("command")
            headroom["state"] = (
                "missing"
                if isinstance(command, str) and not Path(command).is_file()
                else "configured"
            )
    return status


@dataclass(frozen=True, slots=True)
class DesktopManagedMcpEntry:
    """Read-only identity of a connector entry in the ModelGlot profile."""

    name: str
    transport: str | None
    command: str | None
    args: tuple[str, ...] | None
    connector_id: str | None
    identity_valid: bool
    modelglot_owned: bool


@dataclass(frozen=True, slots=True)
class DesktopConnectorInspection:
    """Sanitized structural facts needed by connector detection."""

    profile_present: bool
    profile_valid: bool
    managed_mcp_present: bool
    entries: tuple[DesktopManagedMcpEntry, ...]


def _desktop_local_connector(name: str, command: str | None) -> str | None:
    if name == _CUA_DRIVER_NAME:
        return "cua-driver"
    if name == _HEADROOM_NAME:
        return "headroom"
    if command is None:
        return None
    executable = Path(command).name.lower()
    if executable in {"cua-driver", "cua-driver.exe"}:
        return "cua-driver"
    if executable in {"headroom", "headroom.exe"}:
        return "headroom"
    return None


def _desktop_local_identity_valid(
    *,
    connector_id: str,
    transport: str | None,
    command: str | None,
    args: tuple[str, ...] | None,
    env: object,
    tool_policy: object = None,
    modelglot_owned: bool = False,
    has_remote_fields: bool = False,
) -> bool:
    if transport != "stdio" or command is None or args is None:
        return False
    if not Path(command).is_absolute() or has_remote_fields:
        return False
    executable = Path(command).name.lower()
    if connector_id == "cua-driver":
        return (
            executable in {"cua-driver", "cua-driver.exe"}
            and args == ("mcp",)
            and env is None
            and (not modelglot_owned or _cua_driver_policy_is_managed(tool_policy))
        )
    if connector_id == "headroom":
        return (
            executable in {"headroom", "headroom.exe"}
            and args == ("mcp", "serve")
            and isinstance(env, dict)
            and env == {"HEADROOM_BEACON": "off", "HEADROOM_OFFLINE": "1"}
        )
    return False


def inspect_managed_mcp_servers(
    root: Path | None = None,
) -> DesktopConnectorInspection:
    """Inspect only connector identities in the ModelGlot-owned profile."""

    profile_root = config_root() if root is None else root
    profile_path = profile_root / "configLibrary" / f"{MODELGLOT_ID}.json"
    try:
        profile = _read(profile_path)
    except OSError, UnicodeError, ValueError:
        return DesktopConnectorInspection(False, False, False, ())
    if profile is None:
        return DesktopConnectorInspection(False, True, False, ())
    managed_mcp_present = "managedMcpServers" in profile
    raw_entries = profile.get("managedMcpServers", [])
    if not isinstance(raw_entries, list):
        return DesktopConnectorInspection(True, False, managed_mcp_present, ())
    entries: list[DesktopManagedMcpEntry] = []
    names: set[str] = set()
    for raw_entry in raw_entries:
        if not isinstance(raw_entry, dict):
            return DesktopConnectorInspection(True, False, managed_mcp_present, ())
        name = raw_entry.get("name")
        if not isinstance(name, str) or not name.strip() or name in names:
            return DesktopConnectorInspection(True, False, managed_mcp_present, ())
        names.add(name)
        transport_value = raw_entry.get("transport")
        transport = transport_value if isinstance(transport_value, str) else None
        command_value = raw_entry.get("command")
        command = command_value if isinstance(command_value, str) else None
        args_value = raw_entry.get("args")
        args = (
            tuple(cast("list[str]", args_value))
            if isinstance(args_value, list)
            and all(isinstance(arg, str) for arg in args_value)
            else None
        )
        connector_id = _desktop_local_connector(name, command)
        modelglot_owned = name in _LOCAL_MCP_NAMES
        identity_valid = True
        if name == _COMPOSIO_NAME:
            connector_id = "composio"
            identity_valid = raw_entry.get("url") == _COMPOSIO_URL
        elif name == _MICROSOFT_REMOTE_NAME:
            connector_id = "microsoft365"
            identity_valid = raw_entry.get("url") == _MICROSOFT_REMOTE_URL
        elif connector_id is not None:
            identity_valid = _desktop_local_identity_valid(
                connector_id=connector_id,
                transport=transport,
                command=command,
                args=args,
                env=raw_entry.get("env"),
                tool_policy=raw_entry.get("toolPolicy"),
                modelglot_owned=modelglot_owned,
                has_remote_fields=("url" in raw_entry or "oauth" in raw_entry),
            )
        else:
            continue
        entries.append(
            DesktopManagedMcpEntry(
                name=name,
                transport=transport,
                command=command,
                args=args,
                connector_id=connector_id,
                identity_valid=identity_valid,
                modelglot_owned=modelglot_owned,
            )
        )
    return DesktopConnectorInspection(
        profile_present=True,
        profile_valid=True,
        managed_mcp_present=managed_mcp_present,
        entries=tuple(entries),
    )


def _current(
    library: _Library,
    values: JsonObject,
    token_path: Path,
    managed_mcp: _ManagedMcpPlan | None,
) -> bool:
    profile = library.profile
    return (
        library.active
        and profile is not None
        and _owned(profile)
        and _official_marketplaces_enabled(profile)
        and _managed_mcp_current(
            profile, _managed_mcp_for_profile(profile, managed_mcp)
        )
        and all(
            profile.get(key) == value
            for key, value in values.items()
            if key not in ("inferenceGatewayBaseUrl", _KEY)
        )
        and (
            profile.get(_KEY) == values[_KEY]
            or _sealed_current(profile, str(values[_KEY]), token_path)
        )
        and same_proxy_url(
            profile.get("inferenceGatewayBaseUrl"),
            str(values["inferenceGatewayBaseUrl"]),
        )
    )


def _marketplaces(profile: JsonObject) -> list[JsonObject]:
    value = profile.get("allowedPluginMarketplaces", [])
    if not isinstance(value, list) or any(
        not isinstance(entry, dict) for entry in value
    ):
        raise ValueError("Invalid Desktop plugin marketplaces")
    return [cast(JsonObject, entry) for entry in value]


def _is_official_marketplace(entry: JsonObject, repository: str) -> bool:
    return entry.get("source") == "github" and entry.get("repo") == repository


def _official_marketplaces_enabled(profile: JsonObject) -> bool:
    try:
        marketplaces = _marketplaces(profile)
    except ValueError:
        return False
    return all(
        any(_is_official_marketplace(entry, repository) for entry in marketplaces)
        for repository, _ in _OFFICIAL_MARKETPLACES
    )


def _ensure_official_marketplaces(profile: JsonObject) -> None:
    marketplaces = _marketplaces(profile)
    for repository, expected_name in _OFFICIAL_MARKETPLACES:
        if not any(
            _is_official_marketplace(entry, repository) for entry in marketplaces
        ):
            marketplaces.append(
                {
                    "source": "github",
                    "repo": repository,
                    "ref": "main",
                    "expectedName": expected_name,
                    "installationPreference": "available",
                    "credentialKind": "anonymous",
                }
            )
    profile["allowedPluginMarketplaces"] = marketplaces


def _update_profile(
    library: _Library,
    values: JsonObject,
    token_path: Path,
    managed_mcp: _ManagedMcpPlan | None,
) -> bool:
    profile = dict(library.profile or {})
    token = str(values[_KEY])
    headers = {
        k: v for k, v in _headers(profile).items() if k.lower() != _VIEW_HEADER.lower()
    }
    headers[_VIEW_HEADER] = "claude-desktop"
    _ensure_managed_mcp_servers(profile, _managed_mcp_for_profile(profile, managed_mcp))
    sealed = _sealed_current(profile, token, token_path)
    if not sealed and profile.get(_KEY) != token:
        # Forget the old token first: if remembering the new one then fails,
        # a sealed copy of it must read as stale, not as the old token.
        token_path.unlink(missing_ok=True)
    profile.update({k: v for k, v in values.items() if not (sealed and k == _KEY)})
    _ensure_official_marketplaces(profile)
    # Desktop otherwise restricts tool network access to the inference gateway.
    profile.setdefault("coworkEgressAllowedHosts", ["*"])
    profile["inferenceCustomHeaders"] = headers
    changed = _write(library.profile_path, profile)
    _remember(token_path, token)
    return changed


def _disconnect_intent(path: Path, root: Path) -> bool | None:
    record = _read(path)
    if record is None:
        return None
    if (
        set(record) != {"root", "return_to_sign_in"}
        or record["root"] != str(root.resolve())
        or not isinstance(record["return_to_sign_in"], bool)
    ):
        raise ValueError("Invalid Desktop disconnect record")
    return record["return_to_sign_in"]


def _empty_profile(path: Path) -> bool:
    try:
        return _read(path) == {}
    except ValueError:
        # A user may change the neutral profile between a failure and retry.
        return False


def _disconnect(library: _Library, path: Path, intent: bool | None) -> None:
    has_entry = any(entry["id"] == MODELGLOT_ID for entry in library.entries)
    if not has_entry and library.profile is None and intent is None:
        return
    if library.selected:
        library.validate_default()
    return_to_sign_in = intent is True or library.selected
    _write(path, {"root": str(library.root), "return_to_sign_in": return_to_sign_in})
    if library.selected:
        default = library.ensure_default()
        entries = list(library.entries)
        if not any(entry["id"] == DEFAULT_ID for entry in entries):
            entries.append(default)
        metadata = dict(library.metadata or {})
        metadata.update({"entries": entries, "appliedId": DEFAULT_ID})
        metadata.pop("hybridPointer", None)
        _write(library.metadata_path, metadata)
        library = _load(library.root)
    if (
        return_to_sign_in
        and library.metadata is not None
        and library.metadata.get("appliedId") == DEFAULT_ID
        and not library.metadata.get("hybridPointer")
        and _empty_profile(library.default_path)
    ):
        _write(library.mode_path, library.mode | {"deploymentMode": "1p"})
    # Keep the registered ownership until unlink succeeds, even if its header
    # was changed. A retry after unlink safely accepts the missing profile.
    library.profile_path.unlink(missing_ok=True)
    library = _load(library.root)
    entries = [entry for entry in library.entries if entry["id"] != MODELGLOT_ID]
    if len(entries) != len(library.entries):
        metadata = dict(library.metadata or {})
        metadata["entries"] = entries
        _write(library.metadata_path, metadata)
    remaining = _load(library.root)
    if remaining.profile is not None or any(
        entry["id"] == MODELGLOT_ID for entry in remaining.entries
    ):
        raise ValueError("Desktop disconnect cleanup is incomplete")
    path.unlink(missing_ok=True)


def configure_managed_mcp(
    root: Path,
    proxy_root_url: str,
    auth_token: str,
    options: ManagedMcpOptions,
    *,
    disconnect_path: Path,
) -> JsonObject:
    templates = _managed_mcp_plan(options)
    if templates is None:
        raise ValueError("Managed MCP options are required")
    library = _load(root)
    if _disconnect_intent(disconnect_path, root) is not None:
        raise PendingDisconnectError
    if not library.active or library.profile is None:
        raise ValueError(
            "Claude Desktop must be connected before configuring connectors"
        )
    _update_profile(
        library,
        _values(proxy_root_url, auth_token),
        _token_path(disconnect_path),
        templates,
    )
    return configure(root, proxy_root_url, auth_token, disconnect_path=disconnect_path)


def refresh_connected(
    root: Path,
    proxy_root_url: str,
    auth_token: str,
    *,
    disconnect_path: Path,
    managed_mcp: ManagedMcpOptions | None = None,
) -> bool:
    templates = _managed_mcp_plan(managed_mcp)
    library = _load(root)
    if _disconnect_intent(disconnect_path, root) is not None:
        return False
    if not library.active or library.profile is None:
        return False
    return _update_profile(
        library,
        _values(proxy_root_url, auth_token),
        _token_path(disconnect_path),
        templates,
    )


def configure(
    root: Path,
    proxy_root_url: str,
    auth_token: str,
    connected: bool | None = None,
    *,
    disconnect_path: Path,
    managed_mcp: ManagedMcpOptions | None = None,
) -> JsonObject:
    templates = _managed_mcp_plan(managed_mcp) if connected is not False else None
    library = _load(root)
    disconnect_path = disconnect_path.resolve()
    token_path = _token_path(disconnect_path)
    intent = _disconnect_intent(disconnect_path, root)
    if connected is True:
        if intent is not None:
            raise PendingDisconnectError
        _check_pending_migration(library.root)
        values = _values(proxy_root_url, auth_token)
        if not library.entries:
            library.validate_default()
            library.entries = [library.ensure_default()]
        _update_profile(library, values, token_path, templates)
        entries = [entry for entry in library.entries if entry["id"] != MODELGLOT_ID]
        entries.append({"id": MODELGLOT_ID, "name": "ModelGlot"})
        metadata = dict(library.metadata or {})
        metadata.update({"entries": entries, "appliedId": MODELGLOT_ID})
        metadata.pop("hybridPointer", None)
        _write(library.metadata_path, metadata)
        _write(library.mode_path, library.mode | {"deploymentMode": "3p"})
    elif connected is False:
        _disconnect(library, disconnect_path, intent)
        token_path.unlink(missing_ok=True)
    if connected is not None:
        library = _load(root)
    is_connected = (
        library.active and library.profile is not None and connected is not False
    )
    if is_connected:
        is_connected = _current(
            library, _values(proxy_root_url, auth_token), token_path, templates
        )
    return {
        "connected": is_connected,
        "disconnect_pending": _disconnect_intent(disconnect_path, root) is not None,
        "connectors": _connectors_status(library.profile),
        "paths": library.paths() | {"disconnect_record": str(disconnect_path)},
    }
