"""Ownership-aware manifest of the artifacts installed by ModelGlot's setup.

The installers record every component they touch together with the artifacts
that belong to it. The uninstallers replay that record in reverse so that
teardown mirrors setup: components ModelGlot installed are removed again, while
components that were already present, or that the user changed after the
installation, are preserved.

The manifest deliberately records only what setup installed. User data such as
agent sessions, credentials and project state is never part of a removal plan.

The manifest is a tab separated text file so that the installers can append to
it before the ModelGlot package itself is installed::

    # modelglot install manifest v1
    claude-code\tmodelglot-managed\tvendor-installer\tdelete-path\t/home/u/.local/bin/claude

Every line records one removal step of one component. A component without
removal steps uses ``-`` as the removal kind.
"""

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, cast

from modelglot.core.interprocess_lock import InterprocessFileLock
from modelglot.core.json_types import JsonObject

Ownership = Literal["modelglot-managed", "external"]
RemovalKind = Literal["delete-path", "npm-global", "uv-tool", "path-entry"]

OWNERSHIPS: tuple[Ownership, ...] = ("modelglot-managed", "external")
REMOVAL_KINDS: tuple[RemovalKind, ...] = (
    "delete-path",
    "npm-global",
    "uv-tool",
    "path-entry",
)

MANIFEST_SCHEMA_VERSION = 1
MANIFEST_FILENAME = "install-manifest.txt"
MANIFEST_ENVIRONMENT_OVERRIDE = "MODELGLOT_INSTALL_MANIFEST"
MANIFEST_HEADER = "# modelglot install manifest v1"
MANIFEST_SEPARATOR = "\t"
NO_REMOVAL = "-"
TEARDOWN_FILENAME = "teardown.txt"
_LOCK_TIMEOUT_SECONDS = 30.0

COMPONENT_ORDER: dict[str, int] = {
    "uv": 10,
    "claude-code": 20,
    "codex": 21,
    "pi": 22,
    "opencode": 23,
    "cline": 24,
    "hermes": 25,
    "dsh": 26,
    "grok": 27,
    "muse": 28,
    "agy": 29,
    "aider": 30,
}
DEFAULT_COMPONENT_ORDER = 100
COMPONENT_IDS: tuple[str, ...] = tuple(sorted(COMPONENT_ORDER))


class CleanupError(RuntimeError):
    """A cleanup step cannot be completed without violating its safety contract."""


@dataclass(frozen=True, slots=True)
class Removal:
    """One reversible action recorded for a component."""

    kind: RemovalKind
    target: str

    def as_json(self) -> JsonObject:
        return {"kind": self.kind, "target": self.target}


@dataclass(frozen=True, slots=True)
class Component:
    """A component the setup touched, together with its removal plan."""

    id: str
    ownership: Ownership
    install_method: str
    install_order: int
    removals: tuple[Removal, ...]

    def as_json(self) -> JsonObject:
        return {
            "id": self.id,
            "ownership": self.ownership,
            "install_method": self.install_method,
            "install_order": self.install_order,
            "removals": [removal.as_json() for removal in self.removals],
        }


@dataclass(frozen=True, slots=True)
class Manifest:
    """The recorded setup state of one machine."""

    components: tuple[Component, ...] = ()

    def ordered(self) -> tuple[Component, ...]:
        """Return components in setup order."""

        return tuple(
            sorted(
                self.components,
                key=lambda component: (component.install_order, component.id),
            )
        )

    def removal_order(self) -> tuple[Component, ...]:
        """Return components in reverse setup order."""

        return tuple(reversed(self.ordered()))

    def component(self, identifier: str) -> Component | None:
        for component in self.components:
            if component.id == identifier:
                return component
        return None

    def as_json(self) -> JsonObject:
        return {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "components": [component.as_json() for component in self.ordered()],
        }


def manifest_path() -> Path:
    """Return the manifest location for the current user."""

    override = os.environ.get(MANIFEST_ENVIRONMENT_OVERRIDE)
    if override:
        return Path(override).expanduser().absolute()
    return Path.home() / ".modelglot" / MANIFEST_FILENAME


def teardown_path() -> Path:
    """Return the path of the deferred teardown plan."""

    return manifest_path().with_name(TEARDOWN_FILENAME)


def component_order(identifier: str) -> int:
    """Return the canonical setup order of a known component."""

    return COMPONENT_ORDER.get(identifier, DEFAULT_COMPONENT_ORDER)


class ManifestStore:
    """Atomic storage for the install manifest."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = manifest_path() if path is None else path

    def load(self) -> Manifest:
        if not self.path.exists():
            return Manifest()
        try:
            text = self.path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            raise CleanupError(
                f"The install manifest at {self.path} is unreadable or invalid."
            ) from exc
        components: dict[str, Component] = {}
        for number, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            component = self._parse_line(stripped, number)
            existing = components.get(component.id)
            removals = list(existing.removals) if existing is not None else []
            removals.extend(
                removal for removal in component.removals if removal not in removals
            )
            components[component.id] = Component(
                id=component.id,
                ownership=component.ownership,
                install_method=component.install_method,
                install_order=component.install_order,
                removals=tuple(removals),
            )
        return Manifest(tuple(components.values()))

    @staticmethod
    def _parse_line(line: str, number: int) -> Component:
        parts = line.split(MANIFEST_SEPARATOR)
        if len(parts) != 5:
            raise CleanupError(f"The install manifest line {number} is malformed.")
        identifier, ownership, method, kind, target = parts
        if (
            not identifier
            or ownership not in OWNERSHIPS
            or not method
            or (kind != NO_REMOVAL and kind not in REMOVAL_KINDS)
            or (kind != NO_REMOVAL and not target)
        ):
            raise CleanupError(f"The install manifest line {number} is malformed.")
        removals: tuple[Removal, ...] = ()
        if kind != NO_REMOVAL:
            removals = (Removal(kind, target),)
        return Component(
            id=identifier,
            ownership=ownership,
            install_method=method,
            install_order=component_order(identifier),
            removals=removals,
        )

    def save(self, manifest: Manifest) -> None:
        temporary: Path | None = None
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with open(
                self.path.with_name(f".{self.path.name}.tmp"),
                "w",
                encoding="utf-8",
                newline="\n",
            ) as output:
                temporary = Path(output.name)
                output.write(f"{MANIFEST_HEADER}\n")
                for component in manifest.ordered():
                    if not component.removals:
                        output.write(
                            MANIFEST_SEPARATOR.join(
                                (
                                    component.id,
                                    component.ownership,
                                    component.install_method,
                                    NO_REMOVAL,
                                    NO_REMOVAL,
                                )
                            )
                            + "\n"
                        )
                        continue
                    for removal in component.removals:
                        output.write(
                            MANIFEST_SEPARATOR.join(
                                (
                                    component.id,
                                    component.ownership,
                                    component.install_method,
                                    removal.kind,
                                    removal.target,
                                )
                            )
                            + "\n"
                        )
            if os.name != "nt":
                temporary.chmod(0o600)
            os.replace(temporary, self.path)
        except OSError as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise CleanupError(
                f"The install manifest at {self.path} could not be written."
            ) from exc

    def record(self, component: Component) -> Manifest:
        """Merge a component into the manifest, replacing its previous record."""

        lock = InterprocessFileLock(self.path.with_name(f"{self.path.name}.lock"))
        if not lock.acquire(wait=True, timeout=_LOCK_TIMEOUT_SECONDS):
            raise CleanupError("Another ModelGlot install operation is in progress.")
        try:
            manifest = self.load()
            components = [
                existing
                for existing in manifest.components
                if existing.id != component.id
            ]
            components.append(component)
            updated = Manifest(tuple(components))
            self.save(updated)
            return updated
        finally:
            lock.release()


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


Runner = Callable[[Sequence[str], float], CommandResult]


def _run_command(argv: Sequence[str], timeout: float) -> CommandResult:
    try:
        result = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise CleanupError(
            f"Could not execute {Path(argv[0]).name}: {type(exc).__name__}."
        ) from exc
    return CommandResult(result.returncode, result.stdout, result.stderr)


@dataclass(frozen=True, slots=True)
class RemovalOutcome:
    """The result of one recorded removal."""

    component: str
    kind: RemovalKind
    target: str
    action: str
    message: str | None = None

    def as_json(self) -> JsonObject:
        payload: JsonObject = {
            "kind": self.kind,
            "target": self.target,
            "action": self.action,
        }
        if self.message is not None:
            payload["message"] = self.message
        return payload


@dataclass(frozen=True, slots=True)
class CleanupReport:
    """The aggregated result of a cleanup run."""

    outcomes: tuple[RemovalOutcome, ...] = ()
    deferred: tuple[RemovalOutcome, ...] = ()

    @property
    def failed(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    outcome.component
                    for outcome in self.outcomes
                    if outcome.action == "error"
                }
            )
        )

    @property
    def removed(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                {
                    outcome.component
                    for outcome in self.outcomes
                    if outcome.action == "removed"
                }
            )
        )

    def as_json(self) -> JsonObject:
        results: dict[str, list[JsonObject]] = {}
        for outcome in self.outcomes:
            results.setdefault(outcome.component, []).append(outcome.as_json())
        return {
            "removed": list(self.removed),
            "failed": list(self.failed),
            "results": cast("JsonObject", results),
            "deferred": [outcome.as_json() for outcome in self.deferred],
        }


_PATH_ASSIGNMENT = re.compile(
    r"^(?P<prefix>(?:export\s+)?PATH\s*=\s*)(?P<value>\"[^\"]*\"|'[^']*'|[^\s#]*)"
    r"(?P<suffix>.*)$"
)


def _expand_home(value: str, home: Path | None) -> str:
    """Expand ``$HOME`` and ``~`` against the home directory of the run."""

    if home is None:
        return os.path.expanduser(value)
    text = value
    for prefix in ("${HOME}", "$HOME"):
        if text.startswith(prefix):
            return str(home) + text[len(prefix) :]
    if text.startswith("~"):
        return str(home) + text[1:]
    return text


def _normalize_entry(entry: str, home: Path | None = None) -> str:
    value = _expand_home(entry.strip().strip("\"'"), home)
    return os.path.normcase(os.path.normpath(value))


def _entry_matches(entry: str, directory: str, home: Path | None = None) -> bool:
    candidate = entry.strip()
    if not candidate:
        return False
    expanded = _expand_home(candidate.strip("\"'"), home)
    if expanded.startswith("$") or expanded.startswith("%"):
        return False
    return _normalize_entry(expanded) == _normalize_entry(directory, home)


def _token_matches(token: str, directory: str, home: Path | None = None) -> bool:
    return _entry_matches(token, directory, home)


def _rewrite_path_line(
    line: str, directory: str, home: Path | None = None
) -> str | None:
    """Remove ``directory`` from a PATH assignment; ``None`` drops the line."""

    stripped = line.strip()
    if stripped.startswith("set ") and "PATH" in stripped:
        tokens = stripped.split()
        kept = [token for token in tokens if not _token_matches(token, directory, home)]
        if len(kept) == len(tokens):
            return line
        if "PATH" not in kept:
            return line
        return " ".join(kept) + "\n"
    match = _PATH_ASSIGNMENT.match(line)
    if match is None:
        return line
    value = match.group("value")
    quote = ""
    if value.startswith(('"', "'")) and value.endswith(('"', "'")) and len(value) >= 2:
        quote = value[0]
        value = value[1:-1]
    entries = [entry for entry in value.split(":") if entry]
    kept = [entry for entry in entries if not _entry_matches(entry, directory, home)]
    if len(kept) == len(entries):
        return line
    if not kept:
        return None
    rebuilt = ":".join(kept)
    if quote:
        rebuilt = f"{quote}{rebuilt}{quote}"
    suffix = match.group("suffix")
    return f"{match.group('prefix')}{rebuilt}{suffix}\n"


def shell_profile_paths(home: Path) -> tuple[Path, ...]:
    """Return the shell startup files that can carry PATH entries."""

    profiles = [
        home / name
        for name in (".profile", ".bash_profile", ".bashrc", ".zshrc", ".zshenv")
    ]
    fish_config = home / ".config" / "fish" / "config.fish"
    profiles.append(fish_config)
    conf_d = home / ".config" / "fish" / "conf.d"
    if conf_d.is_dir():
        profiles.extend(sorted(conf_d.glob("*.fish")))
    return tuple(profiles)


class _WindowsFunction(Protocol):
    argtypes: tuple[object, ...]
    restype: type[object]

    def __call__(self, *arguments: object) -> int: ...


def _broadcast_environment_change() -> None:
    """Tell Windows shells that the user environment changed."""

    if sys.platform != "win32":
        return
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        send_message_timeout = cast(_WindowsFunction, user32.SendMessageTimeoutW)
        send_message_timeout.argtypes = (
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint64,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        )
        send_message_timeout.restype = ctypes.c_int64
        send_message_timeout(
            ctypes.c_void_p(0xFFFF),
            0x001A,
            0,
            b"Environment",
            0x0002,
            5000,
            None,
        )
    except AttributeError, OSError, ValueError:
        return


class CleanupExecutor:
    """Replay a recorded removal plan with explicit safety guards."""

    def __init__(
        self,
        *,
        home: Path | None = None,
        system: str | None = None,
        runner: Runner | None = None,
    ) -> None:
        self.home = Path.home() if home is None else home
        self.system = os.name if system is None else system
        self._run = _run_command if runner is None else runner

    @property
    def _windows(self) -> bool:
        return self.system == "nt"

    def run(
        self,
        manifest: Manifest,
        *,
        dry_run: bool = False,
        deferred: Sequence[str] = (),
    ) -> CleanupReport:
        """Remove every managed component in reverse setup order."""

        outcomes: list[RemovalOutcome] = []
        deferred_outcomes: list[RemovalOutcome] = []
        deleted: list[Path] = []
        deferred_ids = set(deferred)
        for component in manifest.removal_order():
            if component.ownership != "modelglot-managed":
                outcomes.extend(
                    RemovalOutcome(
                        component=component.id,
                        kind=removal.kind,
                        target=removal.target,
                        action="preserved",
                        message="The component was not installed by ModelGlot.",
                    )
                    for removal in component.removals
                )
                continue
            for removal in component.removals:
                if component.id in deferred_ids:
                    deferred_outcomes.append(
                        RemovalOutcome(
                            component=component.id,
                            kind=removal.kind,
                            target=removal.target,
                            action="deferred",
                        )
                    )
                    continue
                outcome = self._execute(component, removal, dry_run=dry_run)
                outcomes.append(outcome)
                if outcome.action == "removed" and removal.kind == "delete-path":
                    deleted.append(Path(removal.target).expanduser())
        if deleted and not dry_run:
            self._remove_dangling_references(deleted)
            self._remove_emptied_bin_path_entries(deleted)
        return CleanupReport(tuple(outcomes), tuple(deferred_outcomes))

    def _remove_emptied_bin_path_entries(self, deleted: Sequence[Path]) -> None:
        """Drop PATH entries for directories the cleanup emptied.

        Vendor installers publish their own command and add the directory to
        the shell profiles. The recorded artifact is the command file, so the
        directory survives the removal and its PATH entry would dangle. A
        directory that the cleanup emptied and that is not a shared bin
        directory is removed from PATH as well.
        """

        home = self.home.resolve(strict=False)
        shared = self._shared_bin_directories()
        candidates: list[Path] = []
        for path in deleted:
            parent = path.parent
            if parent in shared:
                continue
            resolved = parent.resolve(strict=False)
            if resolved in shared:
                continue
            if resolved == home or home not in resolved.parents:
                continue
            if not parent.is_dir():
                continue
            try:
                if any(parent.iterdir()):
                    continue
            except OSError:
                continue
            candidates.append(resolved)
        for directory in candidates:
            if self._windows:
                self._remove_windows_path_entry(str(directory))
            else:
                self._remove_posix_path_entry(str(directory))

    def _shared_bin_directories(self) -> set[Path]:
        """Return the bin directories that other tools still share."""

        home = self.home.resolve(strict=False)
        shared = {
            home / ".local" / "bin",
            home / ".cargo" / "bin",
        }
        xdg_bin_home = os.environ.get("XDG_BIN_HOME")
        if xdg_bin_home:
            shared.add(Path(xdg_bin_home).expanduser().resolve(strict=False))
        npm = shutil.which("npm")
        if npm is not None:
            prefix = self._capture([npm, "prefix", "-g"])
            if prefix:
                shared.add(Path(prefix).expanduser().resolve(strict=False) / "bin")
        uv = shutil.which("uv")
        if uv is not None:
            tool_bin = self._capture([uv, "tool", "dir", "--bin"])
            if tool_bin:
                shared.add(Path(tool_bin).expanduser().resolve(strict=False))
        return {path.resolve(strict=False) for path in shared}

    def _capture(self, argv: Sequence[str]) -> str:
        """Return the first output line of a probe command, if it succeeds."""

        try:
            result = self._run(argv, 30)
        except OSError:
            return ""
        if result.returncode != 0:
            return ""
        value = result.stdout.strip().splitlines()
        return value[0].strip() if value else ""

    def _execute(
        self, component: Component, removal: Removal, *, dry_run: bool
    ) -> RemovalOutcome:
        try:
            action, message = self._perform(removal, dry_run=dry_run)
        except CleanupError as exc:
            return RemovalOutcome(
                component=component.id,
                kind=removal.kind,
                target=removal.target,
                action="error",
                message=str(exc),
            )
        return RemovalOutcome(
            component=component.id,
            kind=removal.kind,
            target=removal.target,
            action=action,
            message=message,
        )

    def _perform(self, removal: Removal, *, dry_run: bool) -> tuple[str, str | None]:
        if removal.kind == "delete-path":
            return self._remove_path(removal.target, dry_run=dry_run)
        if removal.kind == "npm-global":
            return self._remove_npm_global(removal.target, dry_run=dry_run)
        if removal.kind == "uv-tool":
            return self._remove_uv_tool(removal.target, dry_run=dry_run)
        return self._remove_path_entry(removal.target, dry_run=dry_run)

    def _remove_path(self, target: str, *, dry_run: bool) -> tuple[str, str | None]:
        path = Path(target).expanduser()
        if not path.is_absolute():
            raise CleanupError(f"The recorded path {target} is not absolute.")
        self._assert_removable(path)
        if not path.exists() and not path.is_symlink():
            return "already-absent", None
        if dry_run:
            return "would-remove", None
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as exc:
            raise CleanupError(f"{path} could not be removed: {exc}") from exc
        return "removed", None

    def _assert_removable(self, path: Path) -> None:
        resolved = path.resolve(strict=False)
        home = self.home.resolve(strict=False)
        config = (self.home / ".modelglot").resolve(strict=False)
        forbidden = {
            Path(resolved.anchor),
            home,
            home.parent,
            config,
            manifest_path().resolve(strict=False),
            teardown_path().resolve(strict=False),
        }
        if resolved in forbidden:
            raise CleanupError(f"{path} is never removed by ModelGlot's cleanup.")
        if resolved in home.parents or resolved in config.parents:
            raise CleanupError(f"{path} is never removed by ModelGlot's cleanup.")

    def _remove_npm_global(
        self, package: str, *, dry_run: bool
    ) -> tuple[str, str | None]:
        npm = shutil.which("npm")
        if npm is None:
            raise CleanupError("npm is required to remove global npm packages.")
        if dry_run:
            return "would-remove", None
        argv = (
            ["cmd.exe", "/d", "/c", npm, "uninstall", "-g", package]
            if self._windows
            else [npm, "uninstall", "-g", package]
        )
        result = self._run(argv, 300)
        if result.returncode != 0:
            raise CleanupError(
                f"npm could not uninstall {package} (status {result.returncode})."
            )
        return "removed", None

    def _remove_uv_tool(self, name: str, *, dry_run: bool) -> tuple[str, str | None]:
        uv = shutil.which("uv")
        if uv is None:
            return "already-absent", None
        if dry_run:
            return "would-remove", None
        result = self._run([uv, "tool", "uninstall", name], 300)
        if result.returncode != 0:
            combined = f"{result.stdout}\n{result.stderr}".lower()
            if "not installed" in combined or "no such tool" in combined:
                return "already-absent", None
            raise CleanupError(
                f"uv could not uninstall {name} (status {result.returncode})."
            )
        return "removed", None

    def _remove_path_entry(
        self, directory: str, *, dry_run: bool
    ) -> tuple[str, str | None]:
        if dry_run:
            return "would-remove", None
        if self._windows:
            changed = self._remove_windows_path_entry(directory)
        else:
            changed = self._remove_posix_path_entry(directory)
        return ("removed" if changed else "already-absent"), None

    def _remove_windows_path_entry(self, directory: str) -> bool:
        try:
            import winreg
        except ImportError as exc:  # pragma: no cover - Windows only
            raise CleanupError("The Windows registry is unavailable.") from exc
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                "Environment",
                0,
                winreg.KEY_READ | winreg.KEY_WRITE,
            ) as key:
                try:
                    raw_value, raw_type = cast(
                        "tuple[object, object]", winreg.QueryValueEx(key, "Path")
                    )
                except FileNotFoundError:
                    return False
                entries = [entry for entry in str(raw_value).split(";") if entry]
                kept = [
                    entry
                    for entry in entries
                    if not _entry_matches(entry, directory, self.home)
                ]
                if len(kept) == len(entries):
                    return False
                winreg.SetValueEx(key, "Path", 0, cast("int", raw_type), ";".join(kept))
        except OSError as exc:
            raise CleanupError(f"The user PATH could not be updated: {exc}") from exc
        process_entries = [
            entry for entry in os.environ.get("PATH", "").split(os.pathsep) if entry
        ]
        kept_process = [
            entry
            for entry in process_entries
            if not _entry_matches(entry, directory, self.home)
        ]
        if len(kept_process) != len(process_entries):
            os.environ["PATH"] = os.pathsep.join(kept_process)
        _broadcast_environment_change()
        return True

    def _remove_posix_path_entry(self, directory: str) -> bool:
        changed = False
        for profile in shell_profile_paths(self.home):
            if not profile.is_file():
                continue
            try:
                original = profile.read_text(encoding="utf-8")
            except OSError, UnicodeError:
                continue
            rewritten: list[str] = []
            profile_changed = False
            for line in original.splitlines(keepends=True):
                updated = _rewrite_path_line(line, directory, self.home)
                if updated is None:
                    profile_changed = True
                    continue
                if updated != line:
                    profile_changed = True
                rewritten.append(updated)
            if not profile_changed:
                continue
            try:
                profile.write_text("".join(rewritten), encoding="utf-8")
            except OSError:
                continue
            changed = True
        return changed

    def _remove_dangling_references(self, deleted: Sequence[Path]) -> None:
        """Drop shell lines that point at artifacts the cleanup removed."""

        targets: list[str] = []
        for path in deleted:
            absolute = str(path)
            targets.append(absolute)
            for prefix, replacement in (
                (str(self.home), "$HOME"),
                (str(self.home), "~"),
            ):
                if absolute.startswith(prefix):
                    targets.append(replacement + absolute[len(prefix) :])
            targets.extend(target.replace("\\", "/") for target in list(targets))
        if not targets:
            return
        for profile in shell_profile_paths(self.home):
            if not profile.is_file():
                continue
            try:
                original = profile.read_text(encoding="utf-8")
            except OSError, UnicodeError:
                continue
            kept: list[str] = []
            changed = False
            for line in original.splitlines(keepends=True):
                if any(target in line for target in targets):
                    changed = True
                    continue
                kept.append(line)
            if not changed:
                continue
            try:
                profile.write_text("".join(kept), encoding="utf-8")
            except OSError:
                continue


def write_teardown_plan(path: Path, outcomes: Sequence[RemovalOutcome]) -> None:
    """Write the deferred teardown plan for the uninstall scripts."""

    if not outcomes:
        return
    lines = ["# modelglot deferred teardown plan v1"]
    lines.extend(f"{outcome.kind}\t{outcome.target}" for outcome in outcomes)
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as exc:
        raise CleanupError(
            f"The teardown plan at {path} could not be written."
        ) from exc


def component_payload(component: Component) -> JsonObject:
    """Return the JSON representation of a component record."""

    return component.as_json()
