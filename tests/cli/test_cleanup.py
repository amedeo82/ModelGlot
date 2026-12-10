"""Deterministic coverage for the install manifest and cleanup lifecycle."""

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import pytest

from modelglot.cli import cleanup
from modelglot.cli.install_manifest import (
    MANIFEST_HEADER,
    CleanupError,
    CleanupExecutor,
    CommandResult,
    Component,
    Manifest,
    ManifestStore,
    Ownership,
    Removal,
    Runner,
    component_order,
    write_teardown_plan,
)


def _component(
    identifier: str,
    *,
    ownership: Ownership = "modelglot-managed",
    removals: Sequence[Removal] = (),
) -> Component:
    return Component(
        id=identifier,
        ownership=ownership,
        install_method="vendor-installer",
        install_order=component_order(identifier),
        removals=tuple(removals),
    )


def _executor(
    tmp_path: Path,
    *,
    system: str = "linux",
    runner: Runner | None = None,
) -> CleanupExecutor:
    return CleanupExecutor(
        home=tmp_path / "home",
        system=system,
        runner=runner,
    )


def test_manifest_store_round_trip(tmp_path: Path) -> None:
    store = ManifestStore(tmp_path / "nested" / "install-manifest.txt")
    store.save(
        Manifest(
            (
                _component(
                    "claude-code",
                    removals=(Removal("delete-path", "/home/u/.local/bin/claude"),),
                ),
                _component("cline", removals=(Removal("npm-global", "cline"),)),
            )
        )
    )

    loaded = store.load()

    assert [component.id for component in loaded.ordered()] == ["claude-code", "cline"]
    cline = loaded.component("cline")
    assert cline is not None
    assert cline.removals == (Removal("npm-global", "cline"),)
    assert MANIFEST_HEADER in store.path.read_text(encoding="utf-8")


def test_manifest_store_reads_installer_lines(tmp_path: Path) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(
        "\n".join(
            (
                MANIFEST_HEADER,
                "opencode\tmodelglot-managed\tvendor-installer\tdelete-path\t/home/u/.opencode/bin",
                "opencode\tmodelglot-managed\tvendor-installer\tpath-entry\t/home/u/.opencode/bin",
                "grok\texternal\tvendor-installer\t-\t-",
            )
        )
        + "\n",
        encoding="utf-8",
    )

    loaded = store.load()

    opencode = loaded.component("opencode")
    assert opencode is not None
    assert opencode.ownership == "modelglot-managed"
    assert opencode.removals == (
        Removal("delete-path", "/home/u/.opencode/bin"),
        Removal("path-entry", "/home/u/.opencode/bin"),
    )
    grok = loaded.component("grok")
    assert grok is not None
    assert grok.ownership == "external"
    assert grok.removals == ()


def test_manifest_store_tolerates_byte_order_mark(tmp_path: Path) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    store.path.write_bytes(b"\xef\xbb\xbf" + MANIFEST_HEADER.encode("utf-8") + b"\n")

    assert store.load().components == ()


def test_manifest_store_rejects_malformed_lines(tmp_path: Path) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    store.path.write_text("cline\tmodelglot-managed\n", encoding="utf-8")

    with pytest.raises(CleanupError):
        store.load()


def test_manifest_store_rejects_unknown_ownership(tmp_path: Path) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    store.path.write_text(
        "cline\tmaybe\tvendor-installer\tnpm-global\tcline\n", encoding="utf-8"
    )

    with pytest.raises(CleanupError):
        store.load()


def test_removal_order_reverses_setup_order() -> None:
    manifest = Manifest(
        (
            _component("aider"),
            _component("uv"),
            _component("claude-code"),
        )
    )

    assert [component.id for component in manifest.removal_order()] == [
        "aider",
        "claude-code",
        "uv",
    ]


def test_executor_removes_managed_paths_and_preserves_external(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir(parents=True)
    managed = home / "managed" / "claude"
    managed.parent.mkdir(parents=True)
    managed.write_text("binary", encoding="utf-8")
    external = home / "external" / "grok"
    external.parent.mkdir(parents=True)
    external.write_text("binary", encoding="utf-8")
    manifest = Manifest(
        (
            _component(
                "claude-code",
                removals=(Removal("delete-path", str(managed)),),
            ),
            _component(
                "grok",
                ownership="external",
                removals=(Removal("delete-path", str(external)),),
            ),
        )
    )

    report = _executor(tmp_path).run(manifest)

    assert not managed.exists()
    assert external.exists()
    assert report.failed == ()
    assert report.removed == ("claude-code",)
    payload = report.as_json()
    results = cast("dict[str, list[dict[str, object]]]", payload["results"])
    assert results["grok"][0]["action"] == "preserved"


def test_executor_dry_run_changes_nothing(tmp_path: Path) -> None:
    target = tmp_path / "home" / "artifact"
    target.parent.mkdir(parents=True)
    target.write_text("binary", encoding="utf-8")
    manifest = Manifest(
        (_component("claude-code", removals=(Removal("delete-path", str(target)),)),)
    )

    report = _executor(tmp_path).run(manifest, dry_run=True)

    assert target.exists()
    assert report.outcomes[0].action == "would-remove"


@pytest.mark.parametrize(
    "target_name",
    ["", "home", "home/.modelglot"],
)
def test_executor_refuses_to_delete_protected_paths(
    tmp_path: Path, target_name: str
) -> None:
    home = tmp_path / "home"
    (home / ".modelglot").mkdir(parents=True)
    target = tmp_path / target_name if target_name else home
    manifest = Manifest(
        (_component("claude-code", removals=(Removal("delete-path", str(target)),)),)
    )

    report = _executor(tmp_path).run(manifest)

    assert report.failed == ("claude-code",)
    assert home.exists()


def test_executor_rejects_relative_paths(tmp_path: Path) -> None:
    manifest = Manifest(
        (
            _component(
                "claude-code", removals=(Removal("delete-path", "relative/path"),)
            ),
        )
    )

    report = _executor(tmp_path).run(manifest)

    assert report.failed == ("claude-code",)


def test_executor_defers_components_and_writes_teardown_plan(tmp_path: Path) -> None:
    uv_binary = tmp_path / "home" / ".local" / "bin" / "uv"
    uv_binary.parent.mkdir(parents=True)
    uv_binary.write_text("binary", encoding="utf-8")
    agent = tmp_path / "home" / ".local" / "bin" / "claude"
    agent.write_text("binary", encoding="utf-8")
    manifest = Manifest(
        (
            _component(
                "uv",
                removals=(Removal("delete-path", str(uv_binary)),),
            ),
            _component(
                "claude-code",
                removals=(Removal("delete-path", str(agent)),),
            ),
        )
    )
    plan = tmp_path / "teardown.txt"

    report = _executor(tmp_path).run(manifest, deferred=("uv",))
    write_teardown_plan(plan, report.deferred)

    assert agent.exists() is False
    assert uv_binary.exists()
    assert "delete-path\t" + str(uv_binary) in plan.read_text(encoding="utf-8")


def test_executor_runs_package_manager_removals(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(argv: Sequence[str], _timeout: float) -> CommandResult:
        calls.append(list(argv))
        return CommandResult(0, "", "")

    manifest = Manifest(
        (
            _component("cline", removals=(Removal("npm-global", "cline"),)),
            _component("aider", removals=(Removal("uv-tool", "aider-chat"),)),
        )
    )

    report = _executor(tmp_path, runner=runner).run(manifest)

    assert report.failed == ()
    assert any("uninstall" in call and "cline" in call for call in calls)
    assert any("tool" in call and "aider-chat" in call for call in calls)


def test_executor_removes_posix_path_entry_from_shell_profiles(tmp_path: Path) -> None:
    home = tmp_path / "home"
    profile = home / ".bashrc"
    profile.parent.mkdir(parents=True)
    profile.write_text(
        'export PATH="/home/u/.opencode/bin:$PATH"\nexport OTHER=1\n', encoding="utf-8"
    )
    manifest = Manifest(
        (
            _component(
                "opencode",
                removals=(Removal("path-entry", "/home/u/.opencode/bin"),),
            ),
        )
    )

    report = _executor(tmp_path).run(manifest)

    assert report.failed == ()
    text = profile.read_text(encoding="utf-8")
    assert ".opencode/bin" not in text
    assert "export OTHER=1" in text


def test_executor_removes_dangling_shell_references(tmp_path: Path) -> None:
    home = tmp_path / "home"
    profile = home / ".profile"
    profile.parent.mkdir(parents=True)
    artifact = home / ".local" / "bin" / "env"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("env", encoding="utf-8")
    profile.write_text(
        'source "$HOME/.local/bin/env"\nexport KEEP=1\n', encoding="utf-8"
    )
    manifest = Manifest(
        (_component("uv", removals=(Removal("delete-path", str(artifact)),)),)
    )

    _executor(tmp_path).run(manifest)

    text = profile.read_text(encoding="utf-8")
    assert "env" not in text
    assert "export KEEP=1" in text


def test_executor_removes_path_entry_for_an_emptied_agent_directory(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    bin_dir = home / ".codex" / "bin"
    bin_dir.mkdir(parents=True)
    command = bin_dir / "codex"
    command.write_text("binary", encoding="utf-8")
    profile = home / ".bashrc"
    profile.write_text(
        'export PATH="$HOME/.codex/bin:$PATH"\nexport OTHER=1\n', encoding="utf-8"
    )
    manifest = Manifest(
        (_component("codex", removals=(Removal("delete-path", str(command)),)),)
    )

    report = _executor(tmp_path).run(manifest)

    assert report.failed == ()
    text = profile.read_text(encoding="utf-8")
    assert ".codex/bin" not in text
    assert "export OTHER=1" in text


def test_executor_keeps_shared_bin_directory_in_path(tmp_path: Path) -> None:
    home = tmp_path / "home"
    bin_dir = home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    command = bin_dir / "claude"
    command.write_text("binary", encoding="utf-8")
    profile = home / ".bashrc"
    profile.write_text(
        'export PATH="$HOME/.local/bin:$PATH"\nexport OTHER=1\n', encoding="utf-8"
    )
    manifest = Manifest(
        (_component("claude-code", removals=(Removal("delete-path", str(command)),)),)
    )

    report = _executor(tmp_path).run(manifest)

    assert report.failed == ()
    text = profile.read_text(encoding="utf-8")
    assert ".local/bin" in text


def test_cleanup_cli_records_and_replays(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    target = tmp_path / "home" / "artifact"
    target.parent.mkdir(parents=True)
    target.write_text("binary", encoding="utf-8")
    monkeypatch.setattr(cleanup, "ManifestStore", lambda: store)

    assert (
        cleanup.run(
            [
                "record",
                "--id",
                "claude-code",
                "--ownership",
                "modelglot-managed",
                "--method",
                "vendor-installer",
                "--remove-path",
                str(target),
            ]
        )
        == 0
    )
    assert (
        cleanup.run(
            [
                "record",
                "--id",
                "cline",
                "--ownership",
                "external",
                "--method",
                "npm-global",
                "--remove-npm-global",
                "cline",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert cleanup.run(["show", "--json"]) == 0
    shown = cast("dict[str, object]", json.loads(capsys.readouterr().out))
    components = cast("list[dict[str, object]]", shown["components"])
    assert {entry["id"] for entry in components} == {
        "claude-code",
        "cline",
    }


def test_cleanup_cli_reports_manifest_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = ManifestStore(tmp_path / "install-manifest.txt")
    store.path.write_text("broken\tline\n", encoding="utf-8")
    monkeypatch.setattr(cleanup, "ManifestStore", lambda: store)

    assert cleanup.run(["show"]) == 1


def test_manifest_path_follows_environment_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from modelglot.cli import install_manifest

    target = tmp_path / "custom-manifest.txt"
    monkeypatch.setenv(install_manifest.MANIFEST_ENVIRONMENT_OVERRIDE, str(target))

    assert install_manifest.manifest_path() == target


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell profile behaviour")
def test_shell_profile_paths_include_common_files(tmp_path: Path) -> None:
    from modelglot.cli.install_manifest import shell_profile_paths

    profiles = shell_profile_paths(tmp_path)

    assert tmp_path / ".bashrc" in profiles
    assert tmp_path / ".config" / "fish" / "config.fish" in profiles
