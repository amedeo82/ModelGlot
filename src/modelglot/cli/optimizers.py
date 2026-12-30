"""Pinned, ownership-aware lifecycle for ModelGlot-managed components.

The manifest records, for every optional component, whether ModelGlot
installed it (``modelglot-managed``) or found it already present
(``external``). Updates and removals only ever touch managed artifacts whose
live identity still matches the manifest; external and drifted installations
are preserved. Every manifest transition holds an interprocess lock.
"""

import argparse
import contextlib
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable, Generator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import BinaryIO, Literal, cast
from uuid import uuid4

from packaging.version import InvalidVersion, Version

from modelglot.application.token_optimization import (
    parse_headroom_report,
    parse_rtk_report,
    parse_tool_version,
)
from modelglot.config.optimizer_pins import (
    HEADROOM_VERSION,
    RTK_ASSETS,
    RTK_RELEASE_BASE_URL,
    RTK_VERSION,
)
from modelglot.core.interprocess_lock import InterprocessFileLock
from modelglot.core.json_types import JsonObject, JsonValue

ToolName = Literal["rtk", "headroom", "cua_driver"]
Ownership = Literal["external", "modelglot-managed"]
InstallMethod = Literal["github-release", "uv-tool", "cua-installer"]
TOOLS: tuple[ToolName, ...] = ("rtk", "headroom", "cua_driver")
SUPPORTED_VERSIONS: dict[ToolName, str | None] = {
    "rtk": RTK_VERSION,
    "headroom": HEADROOM_VERSION,
    "cua_driver": None,
}
INSTALL_METHODS: dict[ToolName, InstallMethod] = {
    "rtk": "github-release",
    "headroom": "uv-tool",
    "cua_driver": "cua-installer",
}
EXECUTABLE_NAMES: dict[ToolName, str] = {
    "rtk": "rtk",
    "headroom": "headroom",
    "cua_driver": "cua-driver",
}
CUA_INSTALL_URL = "https://cua.ai/driver/install.{script}"
CUA_UNINSTALL_URL = "https://cua.ai/driver/uninstall.{script}"
_LOCK_TIMEOUT_SECONDS = 30.0
_TOOL_ACTIONS_WITHOUT_RECORD = "not-enabled"


class OptimizerError(RuntimeError):
    """A component cannot be changed without violating its safety contract."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True, slots=True)
class ToolState:
    ownership: Ownership
    version: str
    path: str
    install_method: InstallMethod
    python: str | None = None
    sha256: str | None = None
    configured: tuple[str, ...] | None = None
    home: str | None = None


@dataclass(frozen=True, slots=True)
class OptimizerState:
    enabled: bool = False
    tools: dict[str, ToolState] | None = None

    def records(self) -> dict[str, ToolState]:
        return {} if self.tools is None else dict(self.tools)


Runner = Callable[[Sequence[str], float, str | None], CommandResult]
Fetcher = Callable[[str, Path], None]


def _safe_environment() -> dict[str, str]:
    allowed = {
        "APPDATA",
        "COMSPEC",
        "HOME",
        "LANG",
        "LOCALAPPDATA",
        "NO_COLOR",
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "TEMP",
        "TERM",
        "TMP",
        "USERPROFILE",
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in allowed or key.upper().startswith(("LC_", "XDG_", "CUA_"))
    }
    env["HEADROOM_OFFLINE"] = "1"
    env["HEADROOM_BEACON"] = "off"
    env["RTK_TELEMETRY_DISABLED"] = "1"
    return env


def _run_command(
    argv: Sequence[str], timeout: float, input_text: str | None
) -> CommandResult:
    try:
        result = subprocess.run(
            list(argv),
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            timeout=timeout,
            check=False,
            env=_safe_environment(),
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise OptimizerError(
            f"Could not execute {Path(argv[0]).name}: {type(exc).__name__}."
        ) from exc
    if len(result.stdout) + len(result.stderr) > 1024 * 1024:
        raise OptimizerError(f"{Path(argv[0]).name} returned too much output.")
    return CommandResult(result.returncode, result.stdout, result.stderr)


def _fetch_file(url: str, destination: Path) -> None:
    try:
        stream = cast("BinaryIO", urllib.request.urlopen(url, timeout=30))
        with stream, destination.open("xb") as output:
            while chunk := stream.read(1024 * 1024):
                output.write(chunk)
    except (OSError, ValueError) as exc:
        raise OptimizerError("The pinned RTK archive could not be downloaded.") from exc


def _state_path() -> Path:
    override = os.environ.get("MODELGLOT_OPTIMIZERS_STATE")
    if override:
        return Path(override).expanduser().absolute()
    return Path.home() / ".modelglot" / "optimizers.json"


class StateStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = _state_path() if path is None else path

    def load(self) -> OptimizerState:
        if not self.path.exists():
            return OptimizerState()
        try:
            raw: JsonValue = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OptimizerError(
                f"Component state at {self.path} is unreadable or invalid."
            ) from exc
        if not isinstance(raw, dict) or raw.get("schema_version") not in (1, 2):
            raise OptimizerError("Component state has an unsupported schema.")
        enabled = raw.get("enabled")
        raw_tools = raw.get("tools")
        if not isinstance(enabled, bool) or not isinstance(raw_tools, dict):
            raise OptimizerError("Component state is malformed.")
        tools: dict[str, ToolState] = {}
        for name, value in raw_tools.items():
            if name not in TOOLS or not isinstance(value, dict):
                raise OptimizerError("Component state contains an unknown tool.")
            tools[name] = self._tool_state(name, cast("dict[str, object]", value))
        return OptimizerState(enabled=enabled, tools=tools)

    @staticmethod
    def _tool_state(name: str, value: dict[str, object]) -> ToolState:
        ownership = value.get("ownership")
        method = value.get("install_method")
        version = value.get("version")
        path = value.get("path")
        python = value.get("python")
        sha256 = value.get("sha256")
        raw_configured = value.get("configured")
        home = value.get("home")
        if (
            ownership not in {"external", "modelglot-managed"}
            or method not in {"github-release", "uv-tool", "cua-installer"}
            or not isinstance(version, str)
            or not version
            or not isinstance(path, str)
            or not path
            or (python is not None and not isinstance(python, str))
            or (sha256 is not None and not isinstance(sha256, str))
            or (home is not None and not isinstance(home, str))
        ):
            raise OptimizerError(f"Component state for {name} is malformed.")
        expected_method = INSTALL_METHODS[cast(ToolName, name)]
        if method != expected_method:
            raise OptimizerError(f"Component state for {name} has an invalid method.")
        configured: tuple[str, ...] | None = None
        if raw_configured is not None:
            if not isinstance(raw_configured, list) or not all(
                isinstance(agent, str) and agent for agent in raw_configured
            ):
                raise OptimizerError(f"Component state for {name} is malformed.")
            configured = tuple(raw_configured)
        if sha256 is not None and (
            len(sha256) != 64
            or any(character not in "0123456789abcdef" for character in sha256)
        ):
            raise OptimizerError(f"Component state for {name} has an invalid digest.")
        return ToolState(
            ownership=cast(Ownership, ownership),
            version=version,
            path=path,
            install_method=cast(InstallMethod, method),
            python=python,
            sha256=sha256,
            configured=configured,
            home=home,
        )

    def save(self, state: OptimizerState) -> None:
        payload = {
            "schema_version": 2,
            "enabled": state.enabled,
            "tools": {name: asdict(record) for name, record in state.records().items()},
        }
        temporary: Path | None = None
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                delete=False,
            ) as output:
                temporary = Path(output.name)
                json.dump(payload, output, indent=2, sort_keys=True)
                output.write("\n")
            if os.name != "nt":
                temporary.chmod(0o600)
            os.replace(temporary, self.path)
        except OSError as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise OptimizerError(
                f"Could not save component state at {self.path}."
            ) from exc


class OptimizerManager:
    def __init__(
        self,
        store: StateStore | None = None,
        *,
        runner: Runner = _run_command,
        fetcher: Fetcher = _fetch_file,
        home: Path | None = None,
        system: str | None = None,
        machine: str | None = None,
    ) -> None:
        self.store = StateStore() if store is None else store
        self._run = runner
        self._fetch = fetcher
        self.home = Path.home() if home is None else home
        self.system = sys.platform if system is None else system
        self.machine = (
            platform.machine().lower() if machine is None else machine.lower()
        )

    @contextlib.contextmanager
    def _transition(self) -> Generator[None]:
        lock = InterprocessFileLock(
            self.store.path.with_name(f"{self.store.path.name}.lock")
        )
        if not lock.acquire(wait=True, timeout=_LOCK_TIMEOUT_SECONDS):
            raise OptimizerError(
                "Another ModelGlot component operation is in progress."
            )
        try:
            yield
        finally:
            lock.release()

    def _command(self, argv: Sequence[str], timeout: float = 20) -> CommandResult:
        result = self._run(argv, timeout, None)
        if result.returncode != 0:
            raise OptimizerError(
                f"{Path(argv[0]).name} exited with status {result.returncode}."
            )
        return result

    def _version(self, executable: Path, tool: ToolName) -> str:
        result = self._command([str(executable), "--version"])
        version = parse_tool_version(result.stdout)
        if version is None:
            raise OptimizerError(f"{tool} did not return a recognizable version.")
        return version

    @staticmethod
    def _compare(
        installed: str, supported: str
    ) -> Literal["older", "current", "newer"]:
        try:
            installed_version = Version(installed)
            supported_version = Version(supported)
        except InvalidVersion as exc:
            raise OptimizerError(
                "A component version is invalid or unsupported."
            ) from exc
        if installed_version < supported_version:
            return "older"
        if installed_version > supported_version:
            return "newer"
        return "current"

    def _executable_name(self, tool: ToolName) -> str:
        suffix = ".exe" if self.system == "win32" else ""
        return f"{EXECUTABLE_NAMES[tool]}{suffix}"

    def _rtk_destination(self) -> Path:
        return self.home / ".local" / "bin" / self._executable_name("rtk")

    def _uv_bin(self) -> Path:
        uv = shutil.which("uv")
        if uv is None:
            raise OptimizerError("uv is required to manage Headroom.")
        result = self._command([uv, "tool", "dir", "--bin"])
        value = result.stdout.strip()
        if not value:
            raise OptimizerError("uv did not return its tool bin directory.")
        return Path(value).expanduser().absolute()

    def _assert_uv_ownership(self) -> None:
        uv = shutil.which("uv")
        if uv is None:
            raise OptimizerError("uv is required to manage Headroom.")
        listing = self._command([uv, "tool", "list"]).stdout
        if not any(
            line.split() and line.split()[0] == "headroom-ai"
            for line in listing.splitlines()
        ):
            raise OptimizerError("The headroom command is not a uv headroom-ai tool.")

    def _cua_bin_dir(self) -> Path:
        override = os.environ.get("CUA_DRIVER_RS_INSTALL_DIR")
        if override:
            return Path(override).expanduser()
        if self.system == "win32":
            local_app_data = os.environ.get("LOCALAPPDATA")
            if not local_app_data:
                raise OptimizerError("LOCALAPPDATA is required to locate Cua Driver.")
            return Path(local_app_data) / "Programs" / "Cua" / "cua-driver" / "bin"
        return self.home / ".local" / "bin"

    def _cua_home(self, record: ToolState) -> Path:
        if record.home:
            return Path(record.home).expanduser()
        override = os.environ.get("CUA_DRIVER_RS_HOME")
        if override:
            return Path(override).expanduser()
        return self.home / ".cua-driver"

    def _add_cua_bin_to_path(self) -> None:
        bin_dir = self._cua_bin_dir()
        if not bin_dir.is_dir():
            return
        entries = os.environ.get("PATH", "").split(os.pathsep)
        if str(bin_dir) not in entries:
            os.environ["PATH"] = os.pathsep.join((str(bin_dir), *entries))

    def _cua_installer_argv(self) -> list[str]:
        if self.system == "win32":
            command = (
                "& ([scriptblock]::Create((irm "
                f"'{CUA_INSTALL_URL.format(script='ps1')}')"
                ")) -NoConnect -NoTest -NoAutoStart"
            )
            return [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ]
        script = f"$(curl -fsSL {CUA_INSTALL_URL.format(script='sh')})"
        return [
            "/bin/bash",
            "-c",
            script,
            "cua-driver-install",
            "--no-connect",
            "--no-test",
        ]

    def _cua_uninstaller_argv(self) -> list[str]:
        if self.system == "win32":
            command = (
                "$env:CUA_DRIVER_RS_UNINSTALL_FORCE = '1'; "
                "& ([scriptblock]::Create((irm "
                f"'{CUA_UNINSTALL_URL.format(script='ps1')}')"
                "))"
            )
            return [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ]
        script = f"$(curl -fsSL {CUA_UNINSTALL_URL.format(script='sh')})"
        return ["/bin/bash", "-c", script, "cua-driver-uninstall"]

    @staticmethod
    def _normalized(path: Path) -> Path:
        return path.expanduser().resolve(strict=False)

    def _assert_managed_path(self, tool: ToolName, record: ToolState) -> Path:
        recorded = self._normalized(Path(record.path))
        discovered_value = shutil.which(EXECUTABLE_NAMES[tool])
        discovered = (
            self._normalized(Path(discovered_value)) if discovered_value else None
        )
        if discovered is not None and discovered != recorded:
            raise OptimizerError(
                f"The active {tool} command differs from its managed path; nothing was changed."
            )
        if tool == "rtk":
            expected = self._normalized(self._rtk_destination())
            if recorded != expected:
                raise OptimizerError(
                    "Managed RTK is outside ModelGlot's bin directory."
                )
        elif tool == "headroom":
            expected_parent = self._normalized(self._uv_bin())
            if recorded.parent != expected_parent:
                raise OptimizerError(
                    "Managed Headroom is outside uv's tool bin directory."
                )
            self._assert_uv_ownership()
        else:
            expected_parent = self._normalized(self._cua_bin_dir())
            if recorded.parent != expected_parent:
                raise OptimizerError(
                    "Managed Cua Driver is outside its stable launcher directory."
                )
        return recorded

    def _untracked_state(self, tool: ToolName) -> ToolState | None:
        executable = shutil.which(EXECUTABLE_NAMES[tool])
        if executable is None:
            return None
        path = str(Path(executable).absolute())
        try:
            version = self._version(Path(executable), tool)
        except OptimizerError:
            version = "unknown"
        return ToolState(
            ownership="external",
            version=version,
            path=path,
            install_method=INSTALL_METHODS[tool],
        )

    def initialize(self) -> JsonObject:
        """Create an empty ownership record so removals never lose their state."""

        with self._transition():
            state = self.store.load()
            created = not self.store.path.exists()
            if created:
                self.store.save(OptimizerState(enabled=False, tools={}))
            return {
                "created": created,
                "state_path": str(self.store.path),
                "enabled": state.enabled,
            }

    def status(self) -> JsonObject:
        state = self.store.load()
        records = state.records()
        tools: JsonObject = {}
        for tool in TOOLS:
            record = records.get(tool) or self._untracked_state(tool)
            supported = SUPPORTED_VERSIONS[tool]
            if record is None:
                tools[tool] = {
                    "installed": False,
                    "ownership": None,
                    "update_available": False,
                    "supported_version": supported,
                    "configured": [],
                }
                continue
            comparison: str | None
            if supported is None:
                comparison = None
            else:
                try:
                    comparison = self._compare(record.version, supported)
                except OptimizerError:
                    comparison = None
            tools[tool] = {
                "installed": self._normalized(Path(record.path)).exists(),
                "ownership": record.ownership,
                "installed_version": record.version,
                "supported_version": supported,
                "path": record.path,
                "install_method": record.install_method,
                "comparison": comparison,
                "update_available": comparison == "older",
                "managed": record.ownership == "modelglot-managed",
                "configured": list(record.configured or ()),
            }
        return {
            "enabled": state.enabled,
            "state_path": str(self.store.path),
            "tools": tools,
        }

    def register(
        self,
        tool: ToolName,
        *,
        ownership: Ownership | Literal["preserve"],
        path: Path,
        install_method: InstallMethod,
        python: str | None = None,
        sha256: str | None = None,
        configured: Sequence[str] | None = None,
        home: str | None = None,
    ) -> ToolState:
        if install_method != INSTALL_METHODS[tool]:
            raise OptimizerError(
                f"{tool} cannot be registered with the {install_method} method."
            )
        with self._transition():
            state = self.store.load()
            records = state.records()
            previous = records.get(tool)
            effective_ownership: Ownership = (
                previous.ownership
                if ownership == "preserve" and previous is not None
                else "external"
                if ownership == "preserve"
                else ownership
            )
            if (
                ownership == "preserve"
                and previous is not None
                and previous.ownership == "modelglot-managed"
                and self._normalized(Path(path))
                != self._normalized(Path(previous.path))
            ):
                # A different artifact at registration time is not the one
                # ModelGlot installed; never inherit managed ownership.
                effective_ownership = "external"
            version = self._version(path, tool)
            inherited_python = previous.python if previous is not None else None
            record = ToolState(
                ownership=effective_ownership,
                version=version,
                path=str(path.absolute()),
                install_method=install_method,
                python=python if python is not None else inherited_python,
                sha256=sha256 or (previous.sha256 if previous else None),
                configured=tuple(configured) if configured else None,
                home=home or (previous.home if previous else None),
            )
            records[tool] = record
            self.store.save(OptimizerState(enabled=True, tools=records))
            return record

    def adopt(self, selected: tuple[ToolName, ...]) -> JsonObject:
        with self._transition():
            state = self.store.load()
            records = state.records()
            adopted: JsonObject = {}
            for tool in selected:
                executable_value = shutil.which(EXECUTABLE_NAMES[tool])
                if executable_value is None:
                    raise OptimizerError(
                        f"Cannot adopt {tool}: command not found on PATH."
                    )
                executable = Path(executable_value).absolute()
                previous = records.get(tool)
                candidate = ToolState(
                    ownership="modelglot-managed",
                    version=self._version(executable, tool),
                    path=str(executable),
                    install_method=INSTALL_METHODS[tool],
                    python=previous.python if previous else sys.executable,
                    sha256=self._file_sha256(executable) if tool == "rtk" else None,
                    configured=previous.configured if previous else None,
                    home=(
                        str(self._cua_home(previous))
                        if tool == "cua_driver" and previous is not None
                        else None
                    ),
                )
                self._assert_managed_path(tool, candidate)
                records[tool] = candidate
                adopted[tool] = {
                    "ownership": candidate.ownership,
                    "version": candidate.version,
                }
            self.store.save(OptimizerState(enabled=True, tools=records))
            return adopted

    def update(self, *, dry_run: bool = False) -> JsonObject:
        with self._transition():
            state = self.store.load()
            results: JsonObject = {}
            if not state.enabled:
                return {
                    "enabled": False,
                    "updated": [],
                    "failed": [],
                    "results": results,
                    "dry_run": dry_run,
                }
            records = state.records()
            updated: list[str] = []
            failures: list[str] = []
            for tool in TOOLS:
                record = records.get(tool)
                if record is None:
                    results[tool] = {"action": _TOOL_ACTIONS_WITHOUT_RECORD}
                    continue
                supported = SUPPORTED_VERSIONS[tool]
                if record.ownership == "external":
                    results[tool] = {"action": "external-preserved"}
                    continue
                try:
                    path = self._assert_managed_path(tool, record)
                    if not path.exists():
                        results[tool] = {"action": "missing-preserved"}
                        continue
                    installed = self._version(path, tool)
                    if supported is None:
                        if dry_run:
                            results[tool] = {
                                "action": "would-update",
                                "version": installed,
                            }
                            continue
                        refreshed = self._update_cua(record, path)
                        updated.append(tool)
                        results[tool] = {"action": "updated", "version": refreshed}
                        continue
                    comparison = self._compare(installed, supported)
                    if comparison == "newer":
                        results[tool] = {
                            "action": "newer-preserved",
                            "installed_version": installed,
                            "supported_version": supported,
                        }
                        continue
                    if comparison == "current":
                        results[tool] = {"action": "current", "version": supported}
                        continue
                    if dry_run:
                        results[tool] = {"action": "would-update", "version": supported}
                        continue
                    if tool == "rtk":
                        self._update_rtk(record, path)
                    else:
                        self._update_headroom(record, path, installed)
                    updated.append(tool)
                    results[tool] = {"action": "updated", "version": supported}
                except OptimizerError as exc:
                    failures.append(tool)
                    results[tool] = {"action": "error", "message": str(exc)}
            return {
                "enabled": True,
                "updated": updated,
                "failed": failures,
                "results": results,
                "dry_run": dry_run,
            }

    def remove(
        self,
        *,
        dry_run: bool = False,
        selected: Sequence[ToolName] | None = None,
    ) -> JsonObject:
        with self._transition():
            state = self.store.load()
            records = state.records()
            state_missing = not self.store.path.exists()
            results: JsonObject = {}
            removed: list[str] = []
            failures: list[str] = []
            unresolved: list[str] = []
            targets = tuple(selected) if selected is not None else TOOLS
            for tool in targets:
                record = records.get(tool)
                if record is None:
                    outcome = self._missing_record_outcome(tool, state_missing)
                    results[tool] = outcome
                    if outcome["action"] == "ownership-unknown":
                        unresolved.append(tool)
                    continue
                if record.ownership == "external":
                    results[tool] = {"action": "external-preserved"}
                    continue
                try:
                    outcome = self._remove_tool(tool, record, dry_run=dry_run)
                except OptimizerError as exc:
                    failures.append(tool)
                    results[tool] = {"action": "error", "message": str(exc)}
                    continue
                results[tool] = outcome
                action = outcome["action"]
                if not dry_run and action in {"removed", "already-absent"}:
                    del records[tool]
                    removed.append(tool)
                elif action == "drifted-preserved":
                    unresolved.append(tool)
            if not dry_run:
                self.store.save(OptimizerState(enabled=state.enabled, tools=records))
            return {
                "removed": removed,
                "failed": failures,
                "unresolved": unresolved,
                "results": results,
                "dry_run": dry_run,
            }

    def _missing_record_outcome(
        self, tool: ToolName, state_missing: bool
    ) -> JsonObject:
        if not state_missing:
            return {"action": "not-installed"}
        detected = self._untracked_state(tool)
        if detected is None:
            return {"action": "not-installed"}
        return {
            "action": "ownership-unknown",
            "path": detected.path,
            "message": (
                "The component ownership record is missing; "
                "the artifact was preserved because its owner is unknown."
            ),
        }

    def _remove_tool(
        self, tool: ToolName, record: ToolState, *, dry_run: bool
    ) -> JsonObject:
        if not Path(record.path).exists():
            return {"action": "already-absent", "version": record.version}
        executable = self._assert_managed_path(tool, record)
        if not executable.exists():
            return {"action": "already-absent", "version": record.version}
        # Identity first: a recorded digest never requires executing the
        # artifact; otherwise a read-only version probe detects user drift.
        if record.sha256 is not None and tool == "rtk":
            if self._file_sha256(executable) != record.sha256:
                return {"action": "drifted-preserved"}
            live_version: str | None = None
        else:
            live_version = self._version(executable, tool)
            if live_version != record.version:
                return {
                    "action": "drifted-preserved",
                    "installed_version": live_version,
                }
        if dry_run:
            return {"action": "would-remove", "version": record.version}
        self._remove_component_config(tool, record)
        self._remove_artifact(tool, record)
        if executable.exists():
            raise OptimizerError(
                f"The managed {tool} artifact is still present after removal."
            )
        return {"action": "removed", "version": record.version}

    def _remove_component_config(self, tool: ToolName, record: ToolState) -> None:
        executable = str(Path(record.path))
        agents = record.configured or ()
        if tool == "rtk":
            uninstall_arguments = {
                "claude": ("init", "--global", "--uninstall"),
                "codex": ("init", "--global", "--codex", "--uninstall"),
                "pi": ("init", "--global", "--agent", "pi", "--uninstall"),
            }
            for agent in agents:
                arguments = uninstall_arguments.get(agent)
                if arguments is not None:
                    self._command([executable, *arguments], timeout=60)
        elif tool == "headroom":
            arguments = ["mcp", "uninstall"]
            for agent in agents:
                arguments += ["--agent", agent]
            self._command([executable, *arguments], timeout=60)

    def _remove_artifact(self, tool: ToolName, record: ToolState) -> None:
        if tool == "rtk":
            Path(record.path).unlink()
            return
        if tool == "headroom":
            uv = shutil.which("uv")
            if uv is None:
                raise OptimizerError("uv is required to remove Headroom.")
            self._command([uv, "tool", "uninstall", "headroom-ai"], timeout=120)
            return
        self._remove_cua(record)
        if shutil.which(EXECUTABLE_NAMES[tool]) is not None:
            raise OptimizerError(
                "The Cua Driver launcher is still available after its uninstaller."
            )

    def _remove_cua(self, record: ToolState) -> None:
        home = self._cua_home(record)
        overrides = {
            "CUA_DRIVER_HOME": str(home),
            "CUA_DRIVER_RS_HOME": str(home),
            "CUA_DRIVER_RS_INSTALL_DIR": str(Path(record.path).parent),
        }
        previous = {key: os.environ.get(key) for key in overrides}
        try:
            os.environ.update({key: value for key, value in overrides.items() if value})
            self._command(self._cua_uninstaller_argv(), timeout=600)
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def _update_cua(self, record: ToolState, executable: Path) -> str:
        self._command(self._cua_installer_argv(), timeout=600)
        self._add_cua_bin_to_path()
        current = shutil.which(EXECUTABLE_NAMES["cua_driver"])
        if current is None:
            raise OptimizerError(
                "Cua Driver is not available on PATH after its installation."
            )
        installed_path = self._normalized(Path(current))
        if installed_path != self._normalized(executable):
            raise OptimizerError("Cua Driver's stable launcher changed unexpectedly.")
        installed_version = self._version(installed_path, "cua_driver")
        state = self.store.load()
        records = state.records()
        previous = records.get("cua_driver")
        records["cua_driver"] = ToolState(
            ownership="modelglot-managed",
            version=installed_version,
            path=str(executable.absolute()),
            install_method="cua-installer",
            python=previous.python if previous else None,
            sha256=None,
            configured=previous.configured if previous else None,
            home=record.home or str(self._cua_home(record)),
        )
        self.store.save(OptimizerState(enabled=True, tools=records))
        return installed_version

    @staticmethod
    def _file_sha256(path: Path) -> str:
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            raise OptimizerError(
                f"The artifact at {path} could not be read for identity verification."
            ) from exc
        return digest

    def _asset(self) -> tuple[str, str, str]:
        machine = {
            "amd64": "x86_64",
            "x64": "x86_64",
            "arm64": "aarch64",
        }.get(self.machine, self.machine)
        system = "windows" if self.system.startswith("win") else self.system
        key = f"{system}-{machine}"
        if key not in RTK_ASSETS:
            raise OptimizerError(f"RTK {RTK_VERSION} has no pinned asset for {key}.")
        name, checksum = RTK_ASSETS[key]
        return key, name, checksum

    def _validate_rtk(self, executable: Path, *, full: bool) -> None:
        version = self._version(executable, "rtk")
        if self._compare(version, RTK_VERSION) != "current":
            raise OptimizerError(
                "RTK did not report the pinned version after installation."
            )
        if not full:
            return
        self._command([str(executable), "verify"], timeout=30)
        report = self._command(
            [str(executable), "gain", "--format", "json"], timeout=30
        ).stdout
        try:
            parse_rtk_report(report)
        except ValueError as exc:
            raise OptimizerError(
                "RTK returned an incompatible savings report."
            ) from exc

    def _extract_rtk(self, archive: Path, asset_name: str, destination: Path) -> None:
        expected_name = self._executable_name("rtk")
        expected_entries = sorted([expected_name, "LICENSE", "LICENSE-ENGINE"])
        try:
            if asset_name.endswith(".zip"):
                with zipfile.ZipFile(archive) as bundle:
                    if sorted(bundle.namelist()) != expected_entries:
                        raise OptimizerError(
                            "The RTK archive has an unexpected layout."
                        )
                    if bundle.getinfo(expected_name).is_dir():
                        raise OptimizerError(
                            "The RTK executable is missing from its archive."
                        )
                    bundle.extract(expected_name, destination, pwd=None)
            else:
                with tarfile.open(archive, "r:gz") as bundle:
                    members = bundle.getmembers()
                    if (
                        len(members) != len(expected_entries)
                        or sorted(member.name for member in members) != expected_entries
                        or any(not member.isfile() for member in members)
                    ):
                        raise OptimizerError(
                            "The RTK archive has an unexpected layout."
                        )
                    extracted = bundle.extractfile("rtk")
                    if extracted is None:
                        raise OptimizerError(
                            "The RTK executable is missing from its archive."
                        )
                    with extracted, (destination / "rtk").open("xb") as output:
                        shutil.copyfileobj(extracted, output)
        except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
            raise OptimizerError(
                "The pinned RTK archive could not be extracted."
            ) from exc

    def _update_rtk(self, record: ToolState, destination: Path) -> None:
        _, asset_name, expected_checksum = self._asset()
        backup_directory = self.store.path.parent / "backups"
        backup: Path | None = None
        with tempfile.TemporaryDirectory(prefix="modelglot-rtk-") as temporary:
            root = Path(temporary)
            archive = root / asset_name
            self._fetch(f"{RTK_RELEASE_BASE_URL}/v{RTK_VERSION}/{asset_name}", archive)
            try:
                digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            except OSError as exc:
                raise OptimizerError(
                    "The pinned RTK archive could not be read."
                ) from exc
            if digest != expected_checksum:
                raise OptimizerError(
                    "RTK checksum verification failed; nothing was changed."
                )
            extracted = root / "extracted"
            extracted.mkdir()
            self._extract_rtk(archive, asset_name, extracted)
            candidate = extracted / self._executable_name("rtk")
            if not candidate.is_file() or candidate.stat().st_size == 0:
                raise OptimizerError("The verified RTK executable is missing or empty.")
            self._validate_rtk(candidate, full=False)
            destination.parent.mkdir(parents=True, exist_ok=True)
            had_previous = destination.exists()
            try:
                backup_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                if had_previous:
                    backup = backup_directory / f"rtk-{record.version}-{uuid4().hex}"
                    shutil.copy2(destination, backup)
                candidate.chmod(0o755)
                os.replace(candidate, destination)
                self._validate_rtk(destination, full=True)
                state = self.store.load()
                records = state.records()
                records["rtk"] = ToolState(
                    ownership="modelglot-managed",
                    version=RTK_VERSION,
                    path=str(destination.absolute()),
                    install_method="github-release",
                    python=record.python,
                    sha256=self._file_sha256(destination),
                    configured=record.configured,
                    home=record.home,
                )
                self.store.save(OptimizerState(enabled=True, tools=records))
            except (OSError, OptimizerError) as exc:
                try:
                    if had_previous and backup is not None and backup.exists():
                        os.replace(backup, destination)
                    elif destination.exists():
                        destination.unlink()
                except OSError as rollback_error:
                    raise OptimizerError(
                        "RTK validation failed and its previous executable could not be restored."
                    ) from rollback_error
                if isinstance(exc, OptimizerError):
                    raise
                raise OptimizerError(
                    "RTK replacement failed; the previous version was restored."
                ) from exc

    def _install_headroom(self, version: str, python: str) -> None:
        uv = shutil.which("uv")
        if uv is None:
            raise OptimizerError("uv is required to manage Headroom.")
        package = f"headroom-ai[mcp]=={version}"
        self._command(
            [uv, "tool", "install", "--force", "--python", python, package],
            timeout=300,
        )

    def _validate_headroom(self, executable: Path, *, full: bool) -> None:
        version = self._version(executable, "headroom")
        if self._compare(version, HEADROOM_VERSION) != "current":
            raise OptimizerError(
                "Headroom did not report the pinned version after installation."
            )
        self._command([str(executable), "mcp", "install", "--help"])
        if not full:
            return
        report = self._command(
            [str(executable), "savings", "--json"], timeout=30
        ).stdout
        try:
            parse_headroom_report(report)
        except ValueError as exc:
            raise OptimizerError(
                "Headroom returned an incompatible savings report."
            ) from exc
        self._validate_headroom_mcp(executable)

    def _validate_headroom_mcp(self, executable: Path) -> None:
        capabilities: JsonObject = {}
        empty_params: JsonObject = {}
        requests = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": capabilities,
                    "clientInfo": {"name": "modelglot-update", "version": "1"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": empty_params},
        ]
        payload = "".join(json.dumps(request) + "\n" for request in requests)
        result = self._run([str(executable), "mcp", "serve"], 30, payload)
        if result.returncode != 0:
            raise OptimizerError("Headroom's MCP server failed its initialize check.")
        responses: dict[int, JsonObject] = {}
        try:
            for line in result.stdout.splitlines():
                if not line.strip():
                    continue
                value: JsonValue = json.loads(line)
                if isinstance(value, dict) and isinstance(value.get("id"), int):
                    responses[value["id"]] = cast(JsonObject, value)
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise OptimizerError(
                "Headroom returned invalid MCP protocol output."
            ) from exc
        initialize = responses.get(1)
        tools = responses.get(2)
        if not initialize or not isinstance(initialize.get("result"), dict):
            raise OptimizerError("Headroom did not complete MCP initialize.")
        if not tools or not isinstance(tools.get("result"), dict):
            raise OptimizerError("Headroom did not complete MCP tools/list.")
        tool_result = cast(JsonObject, tools["result"])
        tool_list = tool_result.get("tools")
        if not isinstance(tool_list, list) or not tool_list:
            raise OptimizerError("Headroom exposed no MCP tools after the update.")

    def _update_headroom(
        self, record: ToolState, executable: Path, live_version: str
    ) -> None:
        python = record.python or sys.executable
        try:
            self._install_headroom(HEADROOM_VERSION, python)
            current = shutil.which("headroom")
            if current is None:
                raise OptimizerError(
                    "Headroom is not on PATH after its pinned installation."
                )
            installed_path = self._normalized(Path(current))
            if installed_path != self._normalized(executable):
                raise OptimizerError("Headroom's stable uv shim changed unexpectedly.")
            self._validate_headroom(executable, full=True)
            state = self.store.load()
            records = state.records()
            records["headroom"] = ToolState(
                ownership="modelglot-managed",
                version=HEADROOM_VERSION,
                path=str(executable.absolute()),
                install_method="uv-tool",
                python=python,
                sha256=None,
                configured=record.configured,
                home=record.home,
            )
            self.store.save(OptimizerState(enabled=True, tools=records))
        except OptimizerError as update_error:
            try:
                self._install_headroom(live_version, python)
                if self._version(executable, "headroom") != live_version:
                    raise OptimizerError(
                        "Headroom rollback returned the wrong version."
                    )
            except OptimizerError as rollback_error:
                raise OptimizerError(
                    "Headroom validation failed and its previous version could not be restored."
                ) from rollback_error
            raise OptimizerError(
                "Headroom validation failed; the previous version was restored."
            ) from update_error


def _selected_tools(value: str) -> tuple[ToolName, ...]:
    return TOOLS if value == "all" else (cast(ToolName, value),)


def _print_status(payload: JsonObject) -> None:
    enabled = "enabled" if payload["enabled"] else "disabled"
    print(f"Component lifecycle: {enabled}")
    tools = cast(JsonObject, payload["tools"])
    for name in TOOLS:
        raw = cast(JsonObject, tools[name])
        if not raw["installed"]:
            print(f"{name}: not installed (supported {raw['supported_version']})")
            continue
        ownership = raw["ownership"] or "untracked"
        comparison = raw.get("comparison")
        label = (
            "vendor-channel"
            if comparison is None and raw["supported_version"] is None
            else comparison or "incompatible"
        )
        print(
            f"{name}: {raw.get('installed_version', 'unknown')} "
            f"(supported {raw['supported_version']}, {ownership}, {label})"
        )


def _print_results(payload: JsonObject) -> None:
    results = cast(JsonObject, payload["results"])
    for name, raw in results.items():
        outcome = cast(JsonObject, raw)
        action = str(outcome.get("action"))
        suffix = f": {outcome['message']}" if "message" in outcome else ""
        print(f"{name}: {action}{suffix}")


class _Arguments(argparse.Namespace):
    command: str
    json_output: bool
    tool: str
    ownership: str
    path: Path
    method: str
    python: str | None
    sha256: str | None
    config: list[str] | None
    home: str | None
    dry_run: bool


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="modelglot-optimizers",
        description="Inspect or update ModelGlot-managed RTK, Headroom and Cua Driver components.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser(
        "init", help="Create an empty ownership record so removals never lose state."
    )
    init.add_argument("--json", action="store_true", dest="json_output")
    status = commands.add_parser(
        "status", help="Show installed and supported versions."
    )
    status.add_argument("--json", action="store_true", dest="json_output")
    update = commands.add_parser(
        "update", help="Apply only the release-owned pins to managed installations."
    )
    update.add_argument("--dry-run", action="store_true")
    update.add_argument("--json", action="store_true", dest="json_output")
    remove = commands.add_parser(
        "remove",
        help="Remove ModelGlot-managed components; external installs are preserved.",
    )
    remove.add_argument("--tool", choices=("all", *TOOLS), default="all")
    remove.add_argument("--dry-run", action="store_true")
    remove.add_argument("--json", action="store_true", dest="json_output")
    adopt = commands.add_parser(
        "adopt", help="Explicitly adopt compatible existing installations as managed."
    )
    adopt.add_argument("--tool", choices=("all", *TOOLS), default="all")
    register = commands.add_parser(
        "register", help="Record installer ownership without changing an executable."
    )
    register.add_argument("--tool", choices=TOOLS, required=True)
    register.add_argument(
        "--ownership",
        choices=("preserve", "external", "modelglot-managed"),
        default="preserve",
    )
    register.add_argument("--path", type=Path, required=True)
    register.add_argument(
        "--method",
        choices=("github-release", "uv-tool", "cua-installer"),
        required=True,
    )
    register.add_argument("--python")
    register.add_argument("--sha256")
    register.add_argument("--config", nargs="*", default=None, metavar="AGENT")
    register.add_argument("--home")
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    args = cast("_Arguments", build_parser().parse_args(argv))
    manager = OptimizerManager()
    json_output = args.json_output
    try:
        if args.command == "status":
            payload = manager.status()
            if json_output:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                _print_status(payload)
            return 0
        if args.command == "init":
            payload = manager.initialize()
            if json_output:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                state = "created" if payload["created"] else "already present"
                print(f"Component ownership record {state}: {payload['state_path']}")
            return 0
        if args.command == "register":
            record = manager.register(
                cast("ToolName", args.tool),
                ownership=cast("Ownership | Literal['preserve']", args.ownership),
                path=args.path,
                install_method=cast("InstallMethod", args.method),
                python=args.python,
                sha256=args.sha256,
                configured=args.config,
                home=args.home,
            )
            print(f"{args.tool}: recorded {record.ownership} {record.version}.")
            return 0
        if args.command == "adopt":
            payload = manager.adopt(_selected_tools(args.tool))
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "remove":
            payload = manager.remove(
                dry_run=args.dry_run,
                selected=None if args.tool == "all" else _selected_tools(args.tool),
            )
            if json_output:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                _print_results(payload)
            unresolved = payload.get("unresolved")
            if isinstance(unresolved, list):
                names = [str(name) for name in unresolved]
                if names:
                    print(
                        "Preserved without a verified owner: " + ", ".join(names),
                        file=sys.stderr,
                    )
            if payload["failed"]:
                print(
                    "Component removal failed; rerun the uninstaller to retry.",
                    file=sys.stderr,
                )
                return 1
            return 0
        payload = manager.update(dry_run=args.dry_run)
        if json_output:
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            if not payload["enabled"]:
                print("Component lifecycle is disabled; nothing was changed.")
            else:
                _print_results(payload)
        if payload["failed"]:
            print(
                "Component update failed; rerun modelglot-update to retry.",
                file=sys.stderr,
            )
            return 1
        return 0
    except OptimizerError as exc:
        if json_output:
            print(json.dumps({"error": str(exc)}, indent=2))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 1
