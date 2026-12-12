from pathlib import Path

import pytest

from modelglot.core.json_types import JsonObject
from modelglot.harnesses.claude_desktop_integration import ManagedMcpExecutableError
from modelglot.runtime.connector_components import resolve_connector_executable


def test_resolve_connector_executable_uses_manifest_absolute_path(
    tmp_path: Path,
) -> None:
    command = tmp_path / "cua-driver.exe"
    command.write_text("test executable", encoding="utf-8")

    resolved = resolve_connector_executable(
        "cua-driver",
        status_reader=lambda: {
            "tools": {
                "cua_driver": {
                    "installed": True,
                    "path": str(command.absolute()),
                }
            }
        },
    )

    assert resolved == command.absolute()
    assert resolved.is_absolute()


@pytest.mark.parametrize(
    "status",
    [
        {"tools": {"cua_driver": {"installed": False}}},
        {"tools": {"cua_driver": {"installed": True, "path": "relative"}}},
        {"tools": {"cua_driver": {"installed": True, "path": ""}}},
        {"tools": {}},
        {},
    ],
)
def test_resolve_connector_executable_rejects_unavailable_components(
    status: JsonObject,
) -> None:
    with pytest.raises(ManagedMcpExecutableError) as error:
        resolve_connector_executable("cua-driver", status_reader=lambda: status)

    assert "Cua Driver is not available" in str(error.value)
    assert "Install it" in str(error.value)


def test_resolve_connector_executable_rejects_missing_component_path(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing" / "headroom.exe"

    with pytest.raises(ManagedMcpExecutableError) as error:
        resolve_connector_executable(
            "headroom",
            status_reader=lambda: {
                "tools": {
                    "headroom": {
                        "installed": True,
                        "path": str(missing),
                    }
                }
            },
        )

    assert "Headroom is not available" in str(error.value)
    assert str(missing) not in str(error.value)


def test_resolve_connector_executable_rejects_unrelated_executable(
    tmp_path: Path,
) -> None:
    unrelated = tmp_path / "other.exe"
    unrelated.write_text("test executable", encoding="utf-8")

    with pytest.raises(ManagedMcpExecutableError):
        resolve_connector_executable(
            "cua-driver",
            status_reader=lambda: {
                "tools": {
                    "cua_driver": {
                        "installed": True,
                        "path": str(unrelated),
                    }
                }
            },
        )


def test_resolve_connector_executable_rejects_remote_connector() -> None:
    with pytest.raises(ManagedMcpExecutableError):
        resolve_connector_executable(
            "composio",
            status_reader=lambda: {"tools": {}},
        )
