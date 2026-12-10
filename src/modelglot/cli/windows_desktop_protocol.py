"""Per-user protocol registration for ModelGlot Windows toast actions."""

from modelglot.cli.windows_app_identity import desktop_launcher_path

PROTOCOL_NAME = "modelglot"
PROTOCOL_KEY_PATH = rf"Software\Classes\{PROTOCOL_NAME}"
PROTOCOL_DESCRIPTION = "URL:ModelGlot Desktop Action"
_LAUNCHER_PREFIX = "modelglot-desktop"


def protocol_command() -> str | None:
    """Return the registry command that dispatches ModelGlot action URIs."""

    launcher = desktop_launcher_path()
    if not launcher.name.lower().startswith(_LAUNCHER_PREFIX):
        return None
    return f'"{launcher}" "%1"'


def register_protocol() -> bool:
    """Register the per-user ModelGlot protocol handler for toast actions."""

    command = protocol_command()
    if command is None:
        return False
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            PROTOCOL_KEY_PATH,
            0,
            winreg.KEY_WRITE,
        ) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, PROTOCOL_DESCRIPTION)
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            rf"{PROTOCOL_KEY_PATH}\shell\open\command",
            0,
            winreg.KEY_WRITE,
        ) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
    except OSError:
        return False
    return True
