"""Native update commands delegate to the installer and survive replacement."""

import contextlib
import http.server
import os
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path
from typing import override

import pytest

ROOT = Path(__file__).resolve().parents[2]
RAW_URL = "https://raw.githubusercontent.com/amedeo82/ModelGlot"
REPOSITORY_URL = "https://github.com/amedeo82/ModelGlot"
SCRIPTS = ("modelglot-update", "modelglot-update.cmd")
UPSTREAM_SCRIPTS = ("other-update", "other-update.cmd")
INSTALLED = "1.0.0"
LATEST = {
    "current": INSTALLED,
    "newer-installed": "0.9.0",
}


@contextlib.contextmanager
def installer_server(body: str, status: int, latest: str):
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            base = f"http://127.0.0.1:{server.server_port}"
            payload = (
                body.replace(RAW_URL, base)
                .replace(REPOSITORY_URL, base)
                .encode("utf-8")
            )
            response_status = status
            if self.path == "/releases/latest":
                self.send_response(302)
                self.send_header("Location", f"/releases/tag/v{latest}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path.startswith("/releases/tag/"):
                payload, response_status = b"release page", 200
            elif self.path.endswith("/pyproject.toml"):
                payload = b'[project]\nrequires-python = "==3.15.2"\n[tool.uv]\nrequired-version = ">=0.14.2"\n'
                response_status = 200
            self.send_response(response_status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        @override
        def log_message(self, format: object, *args: object):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}
    )
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def fixture_wheel(
    area: Path,
    url: str,
    package: str = "modelglot",
    scripts: tuple[str, ...] = SCRIPTS,
):
    dist = f"{package.replace('-', '_')}-{INSTALLED}"
    wheel = area / f"{dist}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            f"{dist}.dist-info/METADATA",
            f"Metadata-Version: 2.1\nName: {package}\nVersion: {INSTALLED}\n",
        )
        archive.writestr(
            f"{dist}.dist-info/WHEEL",
            "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        for name in scripts:
            source_path = ROOT / "scripts/update" / name
            source = (
                source_path.read_text(encoding="utf-8")
                if source_path.is_file()
                else "@echo off\nrem upstream fixture\n"
                if name.endswith(".cmd")
                else "#!/bin/sh\nexit 0\n"
            )
            archive.writestr(
                f"{dist}.data/scripts/{name}", source.replace(RAW_URL, url)
            )
        if package == "modelglot":
            archive.writestr(
                "modelglot/__init__.py",
                "import os\n\n"
                "def optimizers():\n"
                "    with open(os.environ['MODELGLOT_TEST_OPTIMIZER_LOG'], 'a') as output:\n"
                "        output.write('update\\n')\n",
            )
            archive.writestr(
                f"{dist}.dist-info/entry_points.txt",
                "[console_scripts]\nmodelglot-optimizers = modelglot:optimizers\n",
            )
        else:
            archive.writestr("modelglot/__init__.py", "")
        archive.writestr(
            f"{dist}.dist-info/RECORD",
            "".join(f"{name},,\n" for name in archive.namelist())
            + f"{dist}.dist-info/RECORD,,\n",
        )
    return wheel


@pytest.mark.parametrize(
    "outcome",
    [
        "success",
        "exit",
        "error",
        "download-error",
        "real-installer",
        "current",
        "newer-installed",
    ],
)
def test_installed_update_delegates_and_survives_replacement(
    tmp_path: Path, outcome: str, powershell_module_paths: dict[str, str]
):
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is required for native script lifecycle coverage")
    area = tmp_path / "José 测试 & (spaces) ! apostrophe'"
    area.mkdir()
    env = {
        key: value
        for key, value in os.environ.items()
        if key != "MODELGLOT_INSTALL_VERSION"
    }
    env.update(
        UV_TOOL_DIR=str(area / "tools"),
        UV_TOOL_BIN_DIR=str(area / "bin"),
        UV_CACHE_DIR=str(area / "cache"),
        UV_NO_CONFIG="1",
        UV_PYTHON_DOWNLOADS="never",
        MODELGLOT_TEST_LAUNCHER=str(
            area
            / "bin"
            / ("modelglot-update.cmd" if os.name == "nt" else "modelglot-update")
        ),
        MODELGLOT_TEST_OPTIMIZER_LOG=str(area / "optimizer.log"),
    )
    if os.name == "nt":
        env["USERPROFILE"] = str(area / "home")
    else:
        env["HOME"] = str(area / "home")
    summary_path = area / "home" / ".modelglot" / "logs" / "last-update.json"
    real_installer = outcome in {
        "real-installer",
        "current",
        "newer-installed",
    }
    installed_package = "modelglot"
    arguments: str | list[str]
    if os.name == "nt":
        powershell = shutil.which("powershell")
        if powershell is None:
            pytest.skip("Windows PowerShell is required for the native update wrapper")
        env["PSMODULEPATH"] = powershell_module_paths[powershell]
        body = """param([switch] $Update, [switch] $VoiceLocal, [string] $TorchBackend, [string] $Ref)
$answer = Read-Host 'Continue'
Write-Output "installer:$Update|$VoiceLocal|$TorchBackend|$answer|$env:MODELGLOT_INSTALL_VERSION"
[IO.File]::WriteAllText($env:MODELGLOT_TEST_LAUNCHER, 'exit /b 99')
"""
        arguments = ""
        expected = "installer:True|False||yes|"
        body += {"exit": "exit 23", "error": "throw 'installer failed'"}.get(
            outcome, ""
        )
    else:
        body = """read -r answer
printf 'installer:%s|%s|%s|%s|%s|%s\\n' "$1" "$2" "$3" "$4" "$answer" "${MODELGLOT_INSTALL_VERSION-}"
printf 'exit 99\\n' > "$MODELGLOT_TEST_LAUNCHER"
"""
        arguments = []
        expected = "installer:--update|||yes|"
        body += {"exit": "exit 23", "error": "exit 1"}.get(outcome, "")
    if real_installer:
        suffix = "ps1" if os.name == "nt" else "sh"
        source = (ROOT / f"scripts/install.{suffix}").read_text(encoding="utf-8")
        if os.name == "nt":
            # The real installer binds the options the stub reports.
            body = body.split("\n", 1)[1]
            body += (
                'Write-Output "marker:[$env:_MODELGLOT_INSTALLER_RELEASE]"\nreturn\n'
            )
            boundary = "\nInitialize-InstallLog\n"
            expected = "installer:True|False||yes|"
        else:
            body += (
                'printf "marker:[%s]\\n" "${_MODELGLOT_INSTALLER_RELEASE-}"\nexit 0\n'
            )
            boundary = "\ninitialize_install_log\n"
            expected = "installer:--update|||yes|"
        assert source.count(boundary) == 1
        body = source.replace(boundary, "\n" + body + boundary)
    latest = LATEST.get(outcome, "2.0.0")
    with installer_server(
        body, 503 if outcome == "download-error" else 200, latest
    ) as (url, requests):
        upstream_wheel = fixture_wheel(area, url, "other-cli", UPSTREAM_SCRIPTS)
        upstream_install = subprocess.run(
            [
                uv,
                "tool",
                "install",
                "--python",
                getattr(sys, "_base_executable", sys.executable),
                str(upstream_wheel),
            ],
            env=env,
            capture_output=True,
            timeout=90,
        )
        assert upstream_install.returncode == 0, upstream_install.stderr
        wheel = fixture_wheel(area, url, installed_package)
        result = subprocess.run(
            [
                uv,
                "tool",
                "install",
                "--python",
                getattr(sys, "_base_executable", sys.executable),
                str(wheel),
            ],
            env=env,
            capture_output=True,
            timeout=90,
        )
        assert result.returncode == 0, result.stderr
        launcher = env["MODELGLOT_TEST_LAUNCHER"]
        command = (
            f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c ""{launcher}" {arguments}"'
            if os.name == "nt"
            else [launcher, *arguments]
        )
        result = subprocess.run(
            command,
            env=env,
            cwd=area,
            input="yes\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = result.stdout + result.stderr
        suffix = "ps1" if os.name == "nt" else "sh"
        main_installer = [f"/main/scripts/install.{suffix}"]
        if not real_installer:
            assert requests == main_installer, output
            if outcome == "download-error":
                assert result.returncode != 0
                assert "installer:" not in result.stdout
            else:
                assert expected in result.stdout, output
                assert result.returncode == {"exit": 23, "error": 1}.get(outcome, 0), (
                    output
                )
        else:
            assert result.returncode == 0, output
            release_requests = [
                *main_installer,
                "/releases/latest",
                f"/releases/tag/v{latest}",
                f"/v{latest}/scripts/install.{suffix}",
            ]
            if outcome == "real-installer":
                release_requests.append(f"/v{latest}/pyproject.toml")
            assert requests == release_requests, output
            if outcome == "real-installer":
                assert "marker:[]" in result.stdout, output
                assert result.stdout.count(expected + latest) == 1, output
            else:
                expected_message = (
                    "is already up to date."
                    if outcome == "current"
                    else "is newer than the published version"
                )
                assert expected_message in output
                assert "marker:" not in result.stdout, output
            assert "Refreshing ModelGlot from main." not in output
            assert "Installer log:" not in result.stdout
        optimizer_log = area / "optimizer.log"
        if outcome in {"success", "real-installer", "current", "newer-installed"}:
            assert optimizer_log.read_text(encoding="utf-8") == "update\n", output
            assert (
                summary_path.read_text(encoding="utf-8").strip()
                == '{"components": "ok", "core": "ok"}'
            ), output
        else:
            assert not optimizer_log.exists(), output
            assert not summary_path.exists(), output
        result = subprocess.run(
            [uv, "tool", "uninstall", installed_package],
            env=env,
            capture_output=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        assert not any((area / "bin" / name).exists() for name in SCRIPTS)
        assert all((area / "bin" / name).is_file() for name in UPSTREAM_SCRIPTS)
