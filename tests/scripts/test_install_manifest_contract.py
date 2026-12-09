"""Contract tests for the install manifest vocabulary shared with the installers."""

import re
from pathlib import Path

from modelglot.cli.install_manifest import (
    COMPONENT_IDS,
    MANIFEST_FILENAME,
    MANIFEST_HEADER,
    NO_REMOVAL,
    REMOVAL_KINDS,
    TEARDOWN_FILENAME,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SHELL_INSTALLER = REPO_ROOT / "scripts" / "install.sh"
POWERSHELL_INSTALLER = REPO_ROOT / "scripts" / "install.ps1"
SHELL_UNINSTALLER = REPO_ROOT / "scripts" / "uninstall.sh"
POWERSHELL_UNINSTALLER = REPO_ROOT / "scripts" / "uninstall.ps1"

SHELL_TEXT = SHELL_INSTALLER.read_text(encoding="utf-8")
POWERSHELL_TEXT = POWERSHELL_INSTALLER.read_text(encoding="utf-8")
SHELL_UNINSTALL_TEXT = SHELL_UNINSTALLER.read_text(encoding="utf-8")
POWERSHELL_UNINSTALL_TEXT = POWERSHELL_UNINSTALLER.read_text(encoding="utf-8")

_SHELL_RECORD_PATTERN = re.compile(
    r"record_install_component\s+(?:\"(?P<id>[a-z0-9][a-z0-9-]*)\"|(?P<plain>[a-z0-9][a-z0-9-]*))\s+"
    r"(?:modelglot-managed|external)\s+"
    r"(?:\"[^\"]*\"|[a-z][a-z-]*)\s+"
    r"(?P<kind>delete-path|npm-global|uv-tool|path-entry|-)\b"
)
_SHELL_COMMAND_RECORD_PATTERN = re.compile(
    r"record_installed_command_component\s+(?P<id>[a-z0-9][a-z0-9-]*)\s+"
    r"(?:\"[^\"]*\"|[a-z][a-z-]*)\s+"
    r"(?:\"[^\"]*\"|[a-z][a-z-]*)\s+"
    r"(?:\"[^\"]*\"|[a-z][a-z-]*)"
)
_POWERSHELL_RECORD_PATTERN = re.compile(
    r"(?:Add-InstallManifestEntry|Record-ExternalInstallComponent)\s+"
    r"-Id\s+\"(?P<id>[a-z0-9][a-z0-9-]*)\""
)
_POWERSHELL_KIND_PATTERN = re.compile(r"-Kind\s+\"(?P<kind>[a-z-]+)\"")


def _shell_recorded_ids() -> set[str]:
    ids = {
        match.group("id") or match.group("plain")
        for match in _SHELL_RECORD_PATTERN.finditer(SHELL_TEXT)
    }
    ids.update(
        match.group("id")
        for match in _SHELL_COMMAND_RECORD_PATTERN.finditer(SHELL_TEXT)
    )
    return ids


def _shell_recorded_kinds() -> set[str]:
    return {match.group("kind") for match in _SHELL_RECORD_PATTERN.finditer(SHELL_TEXT)}


def _powershell_recorded_ids() -> set[str]:
    return {
        match.group("id")
        for match in _POWERSHELL_RECORD_PATTERN.finditer(POWERSHELL_TEXT)
    }


def test_installers_record_every_known_component() -> None:
    assert set(COMPONENT_IDS) == _shell_recorded_ids()
    assert set(COMPONENT_IDS) == _powershell_recorded_ids()


def test_installers_only_use_known_removal_kinds() -> None:
    allowed = set(REMOVAL_KINDS) | {NO_REMOVAL}
    shell_kinds = _shell_recorded_kinds()
    powershell_kinds = {
        match.group("kind")
        for match in _POWERSHELL_KIND_PATTERN.finditer(POWERSHELL_TEXT)
    }

    assert shell_kinds <= allowed
    assert powershell_kinds <= allowed
    assert shell_kinds
    assert powershell_kinds


def test_installers_write_the_shared_manifest_header() -> None:
    assert MANIFEST_FILENAME in SHELL_TEXT
    assert MANIFEST_FILENAME in POWERSHELL_TEXT
    assert MANIFEST_HEADER in SHELL_TEXT
    assert MANIFEST_HEADER in POWERSHELL_TEXT


def test_posix_installer_records_the_agent_program_roots() -> None:
    assert 'hermes_program_dir="$HOME/.hermes/hermes-agent"' in SHELL_TEXT
    assert 'hermes_tools_dir="$HOME/.hermes/tools"' in SHELL_TEXT
    assert '"$pi_agent_dir/install"' in SHELL_TEXT
    assert '"$pi_agent_dir/bin"' in SHELL_TEXT


def test_uninstallers_apply_the_shared_teardown_plan() -> None:
    assert TEARDOWN_FILENAME in SHELL_UNINSTALL_TEXT
    assert TEARDOWN_FILENAME in POWERSHELL_UNINSTALL_TEXT
    assert "modelglot-cleanup" in SHELL_UNINSTALL_TEXT
    assert "modelglot-cleanup" in POWERSHELL_UNINSTALL_TEXT
