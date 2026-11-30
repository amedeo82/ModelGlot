"""Keep the local Windows worker cap applied to every test tree."""

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from tests.worker_limits import (
    WINDOWS_MAX_XDIST_WORKERS,
    XDIST_WORKER_ENV_VAR,
    windows_xdist_worker_cap,
)

_WORKER_HEADER = re.compile(r"created: (\d+)/(\d+) workers")


def test_worker_cap_is_windows_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "name", "nt")
    assert windows_xdist_worker_cap() == WINDOWS_MAX_XDIST_WORKERS
    monkeypatch.setattr(os, "name", "posix")
    assert windows_xdist_worker_cap() is None


def test_explicit_worker_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "name", "nt")
    monkeypatch.setenv(XDIST_WORKER_ENV_VAR, "2")
    assert windows_xdist_worker_cap() == 2
    monkeypatch.setenv(XDIST_WORKER_ENV_VAR, "not-a-number")
    assert windows_xdist_worker_cap() == WINDOWS_MAX_XDIST_WORKERS


def test_every_tree_delegates_to_the_shared_worker_cap(
    pytestconfig: pytest.Config,
) -> None:
    from e2e import conftest as e2e_conftest
    from smoke import conftest as smoke_conftest
    from tests import conftest as tests_conftest

    expected = windows_xdist_worker_cap()
    for module in (tests_conftest, e2e_conftest, smoke_conftest):
        assert module.pytest_xdist_auto_num_workers(pytestconfig) == expected


def test_capped_worker_count_reaches_xdist(tmp_path: Path) -> None:
    (tmp_path / "conftest.py").write_text(
        textwrap.dedent("""
        from tests.worker_limits import windows_xdist_worker_cap

        def pytest_xdist_auto_num_workers(config):
            return windows_xdist_worker_cap()
        """)
    )
    (tmp_path / "test_workers.py").write_text(
        textwrap.dedent("""
        def test_worker(worker_id):
            assert worker_id
        """)
    )
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")
    }
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            str(tmp_path / "pytest.ini"),
            "-p",
            "xdist.plugin",
            "-n",
            "auto",
            str(tmp_path / "test_workers.py"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    header = _WORKER_HEADER.search(result.stdout)
    assert header is not None, result.stdout
    created = int(header.group(1))
    if os.name == "nt":
        assert created == WINDOWS_MAX_XDIST_WORKERS
    else:
        assert created >= 1
