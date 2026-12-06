"""The installers and update launchers share the stable-release channel."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHELL_INSTALLER = ROOT / "scripts/install.sh"
POWERSHELL_INSTALLER = ROOT / "scripts/install.ps1"
SHELL_UPDATE = ROOT / "scripts/update/modelglot-update"
WINDOWS_UPDATE = ROOT / "scripts/update/modelglot-update.cmd"


def test_shell_installer_defaults_to_the_latest_supported_release() -> None:
    script = SHELL_INSTALLER.read_text(encoding="utf-8")

    assert "modelglot_install_ref=${MODELGLOT_INSTALL_REF-}" in script
    assert 'MODELGLOT_MINIMUM_RELEASE="7.0.0"' in script
    assert (
        'compare_modelglot_versions "$modelglot_install_version" '
        '"$MODELGLOT_MINIMUM_RELEASE"'
    ) in script
    assert "No ModelGlot release is available yet; install from --ref main." in script


def test_powershell_installer_defaults_to_the_latest_supported_release() -> None:
    script = POWERSHELL_INSTALLER.read_text(encoding="utf-8")

    assert '$ModelGlotMinimumReleaseVersion = "7.0.0"' in script
    assert (
        "Compare-ModelGlotVersions -Installed $ModelGlotInstallVersion "
        "-Release $ModelGlotMinimumReleaseVersion"
    ) in script
    assert "No ModelGlot release is available yet; install from -Ref main." in script


def test_update_launchers_pin_the_stable_release_channel() -> None:
    shell = SHELL_UPDATE.read_text(encoding="utf-8")
    windows = WINDOWS_UPDATE.read_text(encoding="utf-8")

    assert "MODELGLOT_INSTALL_REF= MODELGLOT_INSTALLER_CORE_ONLY=1" in shell
    assert "-Ref ''" in windows
