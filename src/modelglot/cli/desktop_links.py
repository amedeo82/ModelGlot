"""Open local ModelGlot paths with the platform file manager."""

import subprocess
import sys
from pathlib import Path

_FILE_MANAGER_COMMANDS = {
    "win32": "explorer",
    "darwin": "open",
}


def open_in_file_manager(path: Path) -> None:
    """Open one local path in the platform file manager."""

    target = path.expanduser().resolve()
    command = _FILE_MANAGER_COMMANDS.get(sys.platform, "xdg-open")
    try:
        subprocess.Popen(
            [command, str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        raise OSError(f"Could not open {target} with {command}") from exc
