"""Deterministic coverage for the ownership-aware optimizer lifecycle."""

import hashlib
import io
import json
import os
import tarfile
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

import pytest

from modelglot.cli import optimizers
from modelglot.cli.optimizers import (
    CommandResult,
    OptimizerError,
    OptimizerManager,
    OptimizerState,
    Ownership,
    StateStore,
    ToolState,
)
from modelglot.config.optimizer_pins import HEADROOM_VERSION, RTK_ASSETS, RTK_VERSION
from modelglot.core.json_types import JsonObject


def _result(stdout: str = "", returncode: int = 0) -> CommandResult:
    return CommandResult(returncode, stdout, "")


def _default_runner(
    _argv: Sequence[str], _timeout: float, _input: str | None
) -> CommandResult:
    return _result()


def _noop_fetcher(_url: str, _destination: Path) -> None:
    return None


def _no_which(_name: str) -> str | None:
    return None


def _passthrough_managed_path(_tool: str, record: ToolState) -> Path:
    return Path(record.path)


def _fixed_version(version: str) -> Callable[[Path, str], str]:
    def fake_version(_path: Path, _tool: str) -> str:
        return version

    return fake_version


def _found_which(found: dict[str, str]) -> Callable[[str], str | None]:
    def fake_which(name: str) -> str | None:
        return found.get(name)

    return fake_which


def _record(
    tool: str,
    path: Path,
    *,
    ownership: Ownership = "modelglot-managed",
    version: str | None = None,
) -> ToolState:
    method: optimizers.InstallMethod = "github-release" if tool == "rtk" else "uv-tool"
    return ToolState(
        ownership=ownership,
        version=version or (RTK_VERSION if tool == "rtk" else HEADROOM_VERSION),
        path=str(path),
        install_method=method,
    )


def _manager(
    tmp_path: Path,
    *,
    runner: optimizers.Runner | None = None,
    fetcher: optimizers.Fetcher | None = None,
    system: str = "linux",
    machine: str = "x86_64",
) -> OptimizerManager:
    return OptimizerManager(
        StateStore(tmp_path / "state.json"),
        runner=runner or _default_runner,
        fetcher=fetcher or _noop_fetcher,
        home=tmp_path / "home",
        system=system,
        machine=machine,
    )


def test_state_store_round_trip(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "nested" / "optimizers.json")
    executable = tmp_path / "rtk"
    store.save(
        OptimizerState(
            enabled=True,
            tools={"rtk": _record("rtk", executable, ownership="external")},
        )
    )

    loaded = store.load()

    assert loaded.enabled is True
    assert loaded.records()["rtk"] == _record("rtk", executable, ownership="external")
    if os.name != "nt":
        assert store.path.stat().st_mode & 0o777 == 0o600


def test_status_exposes_configured_targets_without_a_second_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "rtk"
    executable.write_bytes(b"")
    manager = _manager(tmp_path)
    manager.store.save(
        OptimizerState(
            enabled=True,
            tools={
                "rtk": ToolState(
                    ownership="modelglot-managed",
                    version=RTK_VERSION,
                    path=str(executable),
                    install_method="github-release",
                    configured=("claude",),
                )
            },
        )
    )
    monkeypatch.setattr(optimizers.shutil, "which", _no_which)

    status = manager.status()

    tools = cast("dict[str, JsonObject]", status["tools"])
    assert tools["rtk"]["configured"] == ["claude"]


@pytest.mark.parametrize(
    "payload",
    [
        "not-json",
        "{}",
        '{"schema_version": 1, "enabled": true, "tools": []}',
        '{"schema_version": 1, "enabled": true, "tools": {"unknown": {}}}',
        '{"schema_version": 1, "enabled": true, "tools": {"rtk": '
        '{"ownership": "external", "version": "1", "path": "rtk", '
        '"install_method": "uv-tool"}}}',
    ],
)
def test_state_store_rejects_invalid_or_malformed_data(
    tmp_path: Path, payload: str
) -> None:
    path = tmp_path / "optimizers.json"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(OptimizerError):
        StateStore(path).load()


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("win32", "AMD64", "windows-x86_64"),
        ("linux", "x86_64", "linux-x86_64"),
        ("linux", "arm64", "linux-aarch64"),
        ("darwin", "AMD64", "darwin-x86_64"),
        ("darwin", "arm64", "darwin-aarch64"),
    ],
)
def test_rtk_asset_matrix_uses_release_platform_names(
    tmp_path: Path, system: str, machine: str, expected: str
) -> None:
    manager = _manager(tmp_path, system=system, machine=machine)

    key, name, checksum = manager._asset()

    assert key == expected
    assert (name, checksum) == RTK_ASSETS[expected]


def test_rtk_asset_matrix_rejects_unsupported_platform(tmp_path: Path) -> None:
    manager = _manager(tmp_path, system="freebsd", machine="x86_64")

    with pytest.raises(OptimizerError, match="no pinned asset"):
        manager._asset()


def test_disabled_update_does_not_execute_tools(tmp_path: Path) -> None:
    def fail_runner(
        _argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        raise AssertionError("disabled updates must not execute tools")

    manager = _manager(tmp_path, runner=fail_runner)

    assert manager.update() == {
        "enabled": False,
        "updated": [],
        "failed": [],
        "results": {},
        "dry_run": False,
    }


def test_update_preserves_external_and_newer_installations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    external = tmp_path / "external-rtk"
    newer = tmp_path / "newer-headroom"
    newer.write_text("new", encoding="utf-8")
    manager = _manager(tmp_path)
    manager.store.save(
        OptimizerState(
            enabled=True,
            tools={
                "rtk": _record("rtk", external, ownership="external"),
                "headroom": _record("headroom", newer, version="99.0.0"),
            },
        )
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)
    monkeypatch.setattr(manager, "_version", _fixed_version("99.0.0"))

    result = manager.update()

    assert result["updated"] == []
    assert result["failed"] == []
    assert result["results"] == {
        "rtk": {"action": "external-preserved"},
        "headroom": {
            "action": "newer-preserved",
            "installed_version": "99.0.0",
            "supported_version": HEADROOM_VERSION,
        },
        "cua_driver": {"action": "not-enabled"},
    }


def test_register_preserve_keeps_ownership_only_for_the_same_artifact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(tmp_path)
    monkeypatch.setattr(manager, "_version", _fixed_version(RTK_VERSION))
    first = tmp_path / "first-rtk"
    second = tmp_path / "second-rtk"

    managed = manager.register(
        "rtk",
        ownership="modelglot-managed",
        path=first,
        install_method="github-release",
    )
    same_path = manager.register(
        "rtk",
        ownership="preserve",
        path=first,
        install_method="github-release",
    )
    different_path = manager.register(
        "rtk",
        ownership="preserve",
        path=second,
        install_method="github-release",
    )

    assert managed.ownership == "modelglot-managed"
    assert same_path.ownership == "modelglot-managed"
    assert different_path.ownership == "external"
    assert different_path.path == str(second.absolute())
    assert manager.store.load().enabled is True


def test_adopt_rtk_requires_the_stable_managed_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(tmp_path)
    destination = manager._rtk_destination()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(b"existing")
    monkeypatch.setattr(manager, "_version", _fixed_version(RTK_VERSION))
    monkeypatch.setattr(
        optimizers.shutil, "which", _found_which({"rtk": str(destination)})
    )

    adopted = manager.adopt(("rtk",))

    assert adopted == {
        "rtk": {"ownership": "modelglot-managed", "version": RTK_VERSION}
    }
    assert manager.store.load().records()["rtk"].path == str(destination)


def test_headroom_managed_path_requires_uv_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    uv_bin = tmp_path / "uv-bin"
    executable = uv_bin / "headroom"

    def runner(argv: Sequence[str], _timeout: float, _input: str | None):
        if tuple(argv[1:]) == ("tool", "dir", "--bin"):
            return _result(f"{uv_bin}\n")
        if tuple(argv[1:]) == ("tool", "list"):
            return _result("other-tool 1.0.0\n")
        raise AssertionError(argv)

    manager = _manager(tmp_path, runner=runner)
    monkeypatch.setattr(
        optimizers.shutil,
        "which",
        _found_which({"headroom": str(executable), "uv": "/usr/bin/uv"}),
    )

    with pytest.raises(OptimizerError, match="not a uv headroom-ai tool"):
        manager._assert_managed_path("headroom", _record("headroom", executable))


def test_rtk_checksum_failure_preserves_existing_executable(tmp_path: Path) -> None:
    destination = tmp_path / "rtk"
    destination.write_bytes(b"previous")

    def fetch(_url: str, archive: Path) -> None:
        archive.write_bytes(b"wrong archive")

    manager = _manager(tmp_path, fetcher=fetch)

    with pytest.raises(OptimizerError, match="checksum verification failed"):
        manager._update_rtk(_record("rtk", destination, version="0.1.0"), destination)

    assert destination.read_bytes() == b"previous"


def test_rtk_archive_rejects_unexpected_layout(tmp_path: Path) -> None:
    archive = tmp_path / "rtk.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("rtk.exe", "binary")
        bundle.writestr("LICENSE", "license")
        bundle.writestr("LICENSE-ENGINE", "license")
        bundle.writestr("unexpected.txt", "unexpected")
    manager = _manager(tmp_path, system="win32")

    with pytest.raises(OptimizerError, match="unexpected layout"):
        manager._extract_rtk(archive, "rtk.zip", tmp_path / "extracted")


@pytest.mark.parametrize("suffix", [".zip", ".tar.gz"])
def test_rtk_archive_accepts_release_layout_and_extracts_only_executable(
    tmp_path: Path, suffix: str
) -> None:
    archive = tmp_path / f"rtk{suffix}"
    executable = "rtk.exe" if suffix == ".zip" else "rtk"
    if suffix == ".zip":
        with zipfile.ZipFile(archive, "w") as bundle:
            for name in (executable, "LICENSE", "LICENSE-ENGINE"):
                bundle.writestr(name, name)
    else:
        with tarfile.open(archive, "w:gz") as bundle:
            for name in (executable, "LICENSE", "LICENSE-ENGINE"):
                data = name.encode()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                bundle.addfile(info, io.BytesIO(data))
    destination = tmp_path / "extracted"
    destination.mkdir()
    manager = _manager(tmp_path, system="win32" if suffix == ".zip" else "linux")

    manager._extract_rtk(archive, archive.name, destination)

    assert [path.name for path in destination.iterdir()] == [executable]
    assert (destination / executable).read_text() == executable


def test_rtk_full_validation_failure_rolls_back_executable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "rtk"
    destination.write_bytes(b"previous")
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as bundle:
        for name, body in (("rtk", b"next"), ("LICENSE", b""), ("LICENSE-ENGINE", b"")):
            info = tarfile.TarInfo(name)
            info.size = len(body)
            bundle.addfile(info, io.BytesIO(body))
    archive_bytes = data.getvalue()
    monkeypatch.setattr(
        optimizers,
        "RTK_ASSETS",
        {
            **RTK_ASSETS,
            "linux-x86_64": (
                "rtk-test.tar.gz",
                hashlib.sha256(archive_bytes).hexdigest(),
            ),
        },
    )

    def fetch(_url: str, archive: Path) -> None:
        archive.write_bytes(archive_bytes)

    def runner(argv: Sequence[str], _timeout: float, _input: str | None):
        if argv[-1] == "--version":
            return _result(f"rtk {RTK_VERSION}\n")
        if argv[-1] == "verify":
            return _result()
        if argv[-1] == "json":
            return _result("{}")
        raise AssertionError(argv)

    manager = _manager(tmp_path, runner=runner, fetcher=fetch)

    with pytest.raises(OptimizerError, match="incompatible savings report"):
        manager._update_rtk(_record("rtk", destination, version="0.1.0"), destination)

    assert destination.read_bytes() == b"previous"


def test_headroom_validation_failure_reinstalls_previous_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "headroom"
    executable.write_text("previous", encoding="utf-8")
    manager = _manager(tmp_path)
    record = _record("headroom", executable, version="0.1.0")
    installations: list[str] = []

    def fake_install(version: str, _python: str) -> None:
        installations.append(version)

    def failing_validate(_executable: Path, *, full: bool) -> None:
        raise OptimizerError("invalid report")

    monkeypatch.setattr(manager, "_install_headroom", fake_install)
    monkeypatch.setattr(manager, "_validate_headroom", failing_validate)
    monkeypatch.setattr(manager, "_version", _fixed_version(record.version))
    monkeypatch.setattr(
        optimizers.shutil, "which", _found_which({"headroom": str(executable)})
    )

    with pytest.raises(OptimizerError, match="previous version was restored"):
        manager._update_headroom(record, executable, record.version)

    assert installations == [HEADROOM_VERSION, record.version]


def test_headroom_rollback_restores_the_live_previous_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "headroom"
    executable.write_text("previous", encoding="utf-8")
    manager = _manager(tmp_path)
    record = _record("headroom", executable, version="0.1.0")
    installations: list[str] = []

    def fake_install(version: str, _python: str) -> None:
        installations.append(version)

    def failing_validate(_executable: Path, *, full: bool) -> None:
        raise OptimizerError("invalid report")

    monkeypatch.setattr(manager, "_install_headroom", fake_install)
    monkeypatch.setattr(manager, "_validate_headroom", failing_validate)
    monkeypatch.setattr(manager, "_version", _fixed_version("0.2.0"))
    monkeypatch.setattr(
        optimizers.shutil, "which", _found_which({"headroom": str(executable)})
    )

    with pytest.raises(OptimizerError, match="previous version was restored"):
        manager._update_headroom(record, executable, "0.2.0")

    # The stale recorded version must never be restored over a newer live one.
    assert installations == [HEADROOM_VERSION, "0.2.0"]


def test_headroom_mcp_validation_checks_initialize_and_tools(
    tmp_path: Path,
) -> None:
    requests: list[str | None] = []

    def runner(argv: Sequence[str], _timeout: float, input_text: str | None):
        assert argv[-2:] == ["mcp", "serve"]
        requests.append(input_text)
        return _result(
            "\n".join(
                (
                    json.dumps({"jsonrpc": "2.0", "id": 1, "result": {}}),
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "result": {"tools": [{"name": "optimize"}]},
                        }
                    ),
                )
            )
        )

    manager = _manager(tmp_path, runner=runner)
    manager._validate_headroom_mcp(tmp_path / "headroom")

    assert requests[0] is not None
    assert '"method": "initialize"' in requests[0]
    assert '"method": "tools/list"' in requests[0]


@pytest.mark.parametrize(
    "output",
    [
        "not-json",
        '{"jsonrpc":"2.0","id":1,"result":{}}',
        '{"jsonrpc":"2.0","id":1,"result":{}}\n'
        '{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}',
    ],
)
def test_headroom_mcp_validation_rejects_incomplete_protocol(
    tmp_path: Path, output: str
) -> None:
    def runner(
        _argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        return _result(output)

    manager = _manager(tmp_path, runner=runner)

    with pytest.raises(OptimizerError):
        manager._validate_headroom_mcp(tmp_path / "headroom")


def test_json_errors_are_machine_readable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(_self: OptimizerManager) -> dict[str, object]:
        raise OptimizerError("invalid optimizer state")

    monkeypatch.setattr(OptimizerManager, "status", fail)

    assert optimizers.run(["status", "--json"]) == 1
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"error": "invalid optimizer state"}
    assert captured.err == ""


def test_state_store_migrates_schema_1_and_round_trips_identity(
    tmp_path: Path,
) -> None:
    path = tmp_path / "optimizers.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "enabled": True,
                "tools": {
                    "rtk": {
                        "ownership": "modelglot-managed",
                        "version": RTK_VERSION,
                        "path": str(tmp_path / "rtk"),
                        "install_method": "github-release",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    loaded = StateStore(path).load()

    record = loaded.records()["rtk"]
    assert record.sha256 is None
    assert record.configured is None
    assert record.home is None

    StateStore(path).save(loaded)
    payload = cast("JsonObject", json.loads(path.read_text(encoding="utf-8")))
    assert payload["schema_version"] == 2
    assert StateStore(path).load().records()["rtk"] == record


def test_state_store_round_trips_configured_and_home(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "optimizers.json")
    executable = tmp_path / "bin" / "cua-driver"
    store.save(
        OptimizerState(
            enabled=True,
            tools={
                "cua_driver": ToolState(
                    ownership="modelglot-managed",
                    version="0.71.1",
                    path=str(executable),
                    install_method="cua-installer",
                    configured=("claude", "codex"),
                    home=str(tmp_path / ".cua-driver"),
                )
            },
        )
    )

    record = store.load().records()["cua_driver"]

    assert record.configured == ("claude", "codex")
    assert record.home == str(tmp_path / ".cua-driver")


def test_register_rejects_a_method_that_does_not_own_the_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _manager(tmp_path)
    monkeypatch.setattr(manager, "_version", _fixed_version(RTK_VERSION))

    with pytest.raises(OptimizerError, match="cannot be registered"):
        manager.register(
            "headroom",
            ownership="modelglot-managed",
            path=tmp_path / "headroom",
            install_method="github-release",
        )


def test_update_preserves_a_managed_component_with_a_missing_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_runner(
        _argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        raise AssertionError("missing components must not be reinstalled")

    manager = _manager(tmp_path, runner=fail_runner)
    missing = tmp_path / "missing-rtk"
    manager.store.save(
        OptimizerState(enabled=True, tools={"rtk": _record("rtk", missing)})
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    result = manager.update()

    assert result["updated"] == []
    assert result["failed"] == []
    assert result["results"] == {
        "rtk": {"action": "missing-preserved"},
        "headroom": {"action": "not-enabled"},
        "cua_driver": {"action": "not-enabled"},
    }


def test_update_dry_run_does_not_change_components_or_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_runner(
        _argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        raise AssertionError("dry-run updates must not execute commands")

    def fail_fetch(_url: str, _destination: Path) -> None:
        raise AssertionError("dry-run updates must not download artifacts")

    manager = _manager(tmp_path, runner=fail_runner, fetcher=fail_fetch)
    destination = tmp_path / "bin" / "rtk"
    destination.parent.mkdir()
    destination.write_bytes(b"old")
    manager.store.save(
        OptimizerState(
            enabled=True, tools={"rtk": _record("rtk", destination, version="0.1.0")}
        )
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)
    monkeypatch.setattr(manager, "_version", _fixed_version("0.1.0"))

    result = manager.update(dry_run=True)

    assert result["dry_run"] is True
    assert result["results"] == {
        "rtk": {"action": "would-update", "version": RTK_VERSION},
        "headroom": {"action": "not-enabled"},
        "cua_driver": {"action": "not-enabled"},
    }
    assert destination.read_bytes() == b"old"


def test_update_reports_partial_failures_without_losing_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "headroom"
    executable.write_text("old", encoding="utf-8")
    manager = _manager(tmp_path)
    destination = manager._rtk_destination()
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"old")
    manager.store.save(
        OptimizerState(
            enabled=True,
            tools={
                "rtk": _record("rtk", destination, version="0.1.0"),
                "headroom": _record("headroom", executable, version="0.1.0"),
            },
        )
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    def noop_update_rtk(_record: object, _destination: Path) -> None:
        return None

    def failing_headroom(_record: object, _executable: Path, _live: str) -> None:
        raise OptimizerError("headroom validation failed")

    monkeypatch.setattr(manager, "_update_rtk", noop_update_rtk)
    monkeypatch.setattr(manager, "_update_headroom", failing_headroom)
    monkeypatch.setattr(manager, "_version", _fixed_version("0.1.0"))

    result = manager.update()
    results = cast(JsonObject, result["results"])

    assert result["updated"] == ["rtk"]
    assert result["failed"] == ["headroom"]
    assert results["rtk"] == {"action": "updated", "version": RTK_VERSION}
    assert results["headroom"] == {
        "action": "error",
        "message": "headroom validation failed",
    }


def _write_rtk_state(
    tmp_path: Path,
    destination: Path,
    *,
    ownership: Ownership = "modelglot-managed",
    sha256: str | None = None,
    configured: tuple[str, ...] | None = None,
) -> None:
    manager_state = OptimizerState(
        enabled=True,
        tools={
            "rtk": ToolState(
                ownership=ownership,
                version=RTK_VERSION,
                path=str(destination),
                install_method="github-release",
                sha256=sha256,
                configured=configured,
            )
        },
    )
    StateStore(tmp_path / "state.json").save(manager_state)


def test_remove_deletes_a_managed_rtk_binary_and_its_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "bin" / "rtk"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"managed")
    digest = hashlib.sha256(b"managed").hexdigest()
    store_path = tmp_path / "state.json"
    _write_rtk_state(tmp_path, destination, sha256=digest, configured=("claude", "pi"))
    executed: list[Sequence[str]] = []

    def runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        executed.append(tuple(argv))
        if argv[-1] == "--version":
            return _result(f"rtk {RTK_VERSION}\n")
        return _result()

    manager = OptimizerManager(
        StateStore(store_path),
        runner=runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    result = manager.remove()
    results = cast(JsonObject, result["results"])

    assert result["removed"] == ["rtk"]
    assert results["rtk"] == {"action": "removed", "version": RTK_VERSION}
    assert not destination.exists()
    config_calls = [call for call in executed if "init" in call]
    assert tuple(config_calls[0]) == (
        str(destination),
        "init",
        "--global",
        "--uninstall",
    )
    assert tuple(config_calls[1]) == (
        str(destination),
        "init",
        "--global",
        "--agent",
        "pi",
        "--uninstall",
    )
    assert store_path.exists()
    assert manager.store.load().records() == {}


def test_remove_preserves_a_drifted_managed_rtk_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "bin" / "rtk"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"user-rebuilt")
    store_path = tmp_path / "state.json"
    _write_rtk_state(
        tmp_path, destination, sha256=hashlib.sha256(b"managed").hexdigest()
    )
    executed: list[Sequence[str]] = []

    def runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        executed.append(tuple(argv))
        return _result(f"rtk {RTK_VERSION}\n")

    manager = OptimizerManager(
        StateStore(store_path),
        runner=runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    result = manager.remove()
    results = cast(JsonObject, result["results"])
    rtk_result = cast(JsonObject, results["rtk"])

    assert result["removed"] == []
    assert rtk_result["action"] == "drifted-preserved"
    assert destination.read_bytes() == b"user-rebuilt"
    assert manager.store.load().records()["rtk"].ownership == "modelglot-managed"
    # The digest check never needs to execute the artifact.
    assert executed == []


def test_remove_preserves_external_installations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "bin" / "rtk"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"external")
    store_path = tmp_path / "state.json"
    _write_rtk_state(tmp_path, destination, ownership="external")

    def fail_runner(
        _argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        raise AssertionError("external installations must not be touched")

    manager = OptimizerManager(
        StateStore(store_path),
        runner=fail_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )

    result = manager.remove()
    results = cast(JsonObject, result["results"])

    assert result["removed"] == []
    assert results["rtk"] == {"action": "external-preserved"}
    assert destination.exists()
    assert manager.store.load().records()["rtk"].ownership == "external"


def test_remove_drops_the_record_when_the_binary_is_already_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "bin" / "rtk"
    store_path = tmp_path / "state.json"
    _write_rtk_state(tmp_path, destination)
    manager = OptimizerManager(
        StateStore(store_path),
        runner=_default_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    result = manager.remove()
    results = cast(JsonObject, result["results"])

    assert results["rtk"] == {
        "action": "already-absent",
        "version": RTK_VERSION,
    }
    assert result["removed"] == ["rtk"]
    assert manager.store.load().records() == {}


def test_remove_dry_run_reports_actions_without_mutating_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "bin" / "rtk"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"managed")
    store_path = tmp_path / "state.json"
    _write_rtk_state(
        tmp_path,
        destination,
        sha256=hashlib.sha256(b"managed").hexdigest(),
        configured=("claude",),
    )

    def fail_runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        if argv[-1] == "--version":
            return _result(f"rtk {RTK_VERSION}\n")
        raise AssertionError("dry-run removals must not execute mutating commands")

    manager = OptimizerManager(
        StateStore(store_path),
        runner=fail_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)

    result = manager.remove(dry_run=True)
    results = cast(JsonObject, result["results"])

    assert result["dry_run"] is True
    assert results["rtk"] == {
        "action": "would-remove",
        "version": RTK_VERSION,
    }
    assert destination.exists()
    payload = cast("JsonObject", json.loads(store_path.read_text(encoding="utf-8")))
    tools = cast(JsonObject, payload["tools"])
    rtk_payload = cast(JsonObject, tools["rtk"])
    assert rtk_payload["ownership"] == "modelglot-managed"


def test_remove_uninstalls_a_managed_headroom_uv_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "uv-bin" / "headroom"
    executable.parent.mkdir(parents=True)
    executable.write_text("managed", encoding="utf-8")
    store_path = tmp_path / "state.json"
    StateStore(store_path).save(
        OptimizerState(
            enabled=True,
            tools={
                "headroom": ToolState(
                    ownership="modelglot-managed",
                    version=HEADROOM_VERSION,
                    path=str(executable),
                    install_method="uv-tool",
                    configured=("claude", "codex"),
                )
            },
        )
    )
    executed: list[Sequence[str]] = []

    def runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        executed.append(tuple(argv))
        if argv[-1] == "--version":
            return _result(f"headroom {HEADROOM_VERSION}\n")
        if argv[1:2] == ["tool"] and argv[2:3] == ["uninstall"]:
            executable.unlink()
        return _result()

    manager = OptimizerManager(
        StateStore(store_path),
        runner=runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)
    monkeypatch.setattr(optimizers.shutil, "which", _found_which({"uv": "/usr/bin/uv"}))

    result = manager.remove(selected=("headroom",))

    assert result["removed"] == ["headroom"]
    assert not executable.exists()
    assert ("/usr/bin/uv", "tool", "uninstall", "headroom-ai") in [
        tuple(call) for call in executed
    ]
    assert any("mcp" in call and "uninstall" in call for call in executed)
    assert any("--agent" in call and "claude" in call for call in executed)


def test_remove_runs_the_scoped_cua_uninstaller_and_drops_the_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "cua-bin"
    executable = bin_dir / "cua-driver"
    bin_dir.mkdir(parents=True)
    executable.write_text("managed", encoding="utf-8")
    home = tmp_path / ".cua-driver"
    store_path = tmp_path / "state.json"
    StateStore(store_path).save(
        OptimizerState(
            enabled=True,
            tools={
                "cua_driver": ToolState(
                    ownership="modelglot-managed",
                    version="0.71.1",
                    path=str(executable),
                    install_method="cua-installer",
                    home=str(home),
                )
            },
        )
    )
    executed: list[Sequence[str]] = []
    environments: list[dict[str, str | None]] = []

    def runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        executed.append(tuple(argv))
        environments.append(dict(os.environ))
        if argv[-1] == "--version":
            return _result("cua-driver 0.71.1\n")
        executable.unlink()
        return _result()

    manager = OptimizerManager(
        StateStore(store_path),
        runner=runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)
    monkeypatch.setattr(optimizers.shutil, "which", _no_which)

    result = manager.remove(selected=("cua_driver",))

    assert result["removed"] == ["cua_driver"]
    assert not executable.exists()
    uninstall_calls = [call for call in executed if "uninstall" in " ".join(call)]
    assert len(uninstall_calls) == 1
    assert os.environ.get("CUA_DRIVER_HOME") is None
    assert os.environ.get("CUA_DRIVER_RS_HOME") is None


def test_update_refreshes_a_managed_cua_installation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "cua-bin"
    executable = bin_dir / "cua-driver"
    bin_dir.mkdir(parents=True)
    executable.write_text("managed", encoding="utf-8")
    store_path = tmp_path / "state.json"
    StateStore(store_path).save(
        OptimizerState(
            enabled=True,
            tools={
                "cua_driver": ToolState(
                    ownership="modelglot-managed",
                    version="0.70.0",
                    path=str(executable),
                    install_method="cua-installer",
                    home=str(tmp_path / ".cua-driver"),
                )
            },
        )
    )
    executed: list[Sequence[str]] = []

    def runner(
        argv: Sequence[str], _timeout: float, _input: str | None
    ) -> CommandResult:
        executed.append(tuple(argv))
        if argv[-1] == "--version":
            return _result("cua-driver 0.71.1\n")
        return _result()

    manager = OptimizerManager(
        StateStore(store_path),
        runner=runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(manager, "_assert_managed_path", _passthrough_managed_path)
    monkeypatch.setattr(
        optimizers.shutil, "which", _found_which({"cua-driver": str(executable)})
    )

    def noop_add_cua_bin_to_path() -> None:
        return None

    monkeypatch.setattr(manager, "_add_cua_bin_to_path", noop_add_cua_bin_to_path)

    result = manager.update()
    results = cast(JsonObject, result["results"])

    assert result["updated"] == ["cua_driver"]
    assert results["cua_driver"] == {"action": "updated", "version": "0.71.1"}
    installer_calls = [call for call in executed if "install" in " ".join(call)]
    assert len(installer_calls) == 1
    record = manager.store.load().records()["cua_driver"]
    assert record.version == "0.71.1"
    assert record.ownership == "modelglot-managed"


def test_initialize_creates_an_empty_ownership_record(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    manager = OptimizerManager(
        store,
        runner=_default_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )

    first = manager.initialize()
    second = manager.initialize()

    assert first["created"] is True
    assert second["created"] is False
    assert store.path.exists()
    assert store.load().records() == {}


def test_remove_reports_artifacts_without_ownership_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "bin" / "rtk"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"external")
    store_path = tmp_path / "state.json"
    manager = OptimizerManager(
        StateStore(store_path),
        runner=_default_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(
        optimizers.shutil, "which", _found_which({"rtk": str(executable)})
    )

    result = manager.remove()
    results = cast(JsonObject, result["results"])

    assert result["failed"] == []
    assert result["unresolved"] == ["rtk"]
    assert cast(JsonObject, results["rtk"])["action"] == "ownership-unknown"
    assert executable.exists()


def test_remove_succeeds_when_a_managed_headroom_tool_is_already_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store_path = tmp_path / "state.json"
    StateStore(store_path).save(
        OptimizerState(
            enabled=True,
            tools={
                "headroom": ToolState(
                    ownership="modelglot-managed",
                    version=HEADROOM_VERSION,
                    path=str(tmp_path / "uv-bin" / "headroom"),
                    install_method="uv-tool",
                )
            },
        )
    )
    manager = OptimizerManager(
        StateStore(store_path),
        runner=_default_runner,
        fetcher=_noop_fetcher,
        home=tmp_path / "home",
    )
    monkeypatch.setattr(optimizers.shutil, "which", _no_which)

    result = manager.remove(selected=("headroom",))
    results = cast(JsonObject, result["results"])

    assert result["failed"] == []
    assert result["removed"] == ["headroom"]
    assert cast(JsonObject, results["headroom"])["action"] == "already-absent"
