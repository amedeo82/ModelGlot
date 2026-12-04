import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from io import StringIO
from pathlib import Path

import pytest

from modelglot.cli import branding

_SH_WORDMARK = re.compile(r'^UI_WORDMARK_(?P<index>\d)="(?P<line>.*)"$')
_PS_WORDMARK_LINE = re.compile(r'^\s*"(?P<line>[# ]+)"\s*,?\s*$')


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _shell_interpreter() -> str:
    sh = shutil.which("sh")
    if sh is None:
        pytest.skip("sh is not available on this platform")
    return sh


def _read(relative: str) -> str:
    return (_repo_root() / relative).read_text(encoding="utf-8")


def _shell_wordmark(script: str) -> list[str]:
    lines = [
        match.group("line").rstrip()
        for match in (_SH_WORDMARK.match(line) for line in script.splitlines())
        if match is not None
    ]
    return sorted(lines)


def _powershell_wordmark(script: str) -> list[str]:
    lines = []
    inside = False
    for line in script.splitlines():
        if line.startswith("$script:UiWordmark = @("):
            inside = True
            continue
        if inside and line.startswith(")"):
            break
        if not inside:
            continue
        match = _PS_WORDMARK_LINE.match(line)
        if match is not None:
            lines.append(match.group("line").replace("#", "█").rstrip())
    return sorted(lines)


@pytest.mark.parametrize(
    "script, extract",
    [
        ("scripts/install.sh", _shell_wordmark),
        ("scripts/install.ps1", _powershell_wordmark),
    ],
)
def test_install_scripts_embed_the_canonical_wordmark(
    script: str, extract: Callable[[str], list[str]]
) -> None:
    expected = sorted(line.rstrip() for line in branding.WORDMARK)
    assert extract(_read(script)) == expected


@pytest.mark.parametrize(
    "script, pattern",
    [
        ("scripts/install.sh", r'^UI_SUBTITLE="(?P<subtitle>.*)"$'),
        ("scripts/install.ps1", r'^\$script:UiSubtitle = "(?P<subtitle>.*)"$'),
    ],
)
def test_install_scripts_embed_the_canonical_subtitle(
    script: str, pattern: str
) -> None:
    match = re.search(pattern, _read(script), re.MULTILINE)
    assert match is not None
    assert match.group("subtitle") == branding.SUBTITLE


@pytest.mark.parametrize(
    "script, marker",
    [
        ("scripts/uninstall.sh", "MODELGLOT — UNINSTALL"),
        ("scripts/uninstall.ps1", "MODELGLOT"),
    ],
)
def test_uninstall_scripts_use_the_compact_uninstall_header(
    script: str, marker: str
) -> None:
    assert marker in _read(script)


def test_install_scripts_embed_the_canonical_tagline_and_metadata() -> None:
    shell = _read("scripts/install.sh")
    assert f'UI_TAGLINE="{branding.TAGLINE}"' in shell
    assert f'UI_METADATA_1="{branding.METADATA[0]}"' in shell
    assert f'UI_METADATA_2="{branding.METADATA[1]}"' in shell
    assert f'UI_METADATA_3="{branding.METADATA[2]}"' in shell
    assert f'UI_URL="{branding.URL}"' in shell

    powershell = _read("scripts/install.ps1")
    assert "$script:UiTagline" in powershell
    assert "$script:UiUrl" in powershell
    assert "$script:UiMetadata" in powershell
    assert "$script:UiGradient" in powershell


def test_install_dry_run_prints_the_banner_without_ansi() -> None:
    result = subprocess.run(
        [
            _shell_interpreter(),
            str(_repo_root() / "scripts" / "install.sh"),
            "--dry-run",
        ],
        cwd=_repo_root(),
        env={**os.environ, "NO_COLOR": "1", "MODELGLOT_INSTALLER_CORE_ONLY": "1"},
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    for line in branding.WORDMARK:
        assert line.rstrip() in result.stdout
    assert branding.SUBTITLE in result.stdout
    assert branding.TAGLINE in result.stdout
    assert branding.URL in result.stdout
    for value in branding.METADATA:
        assert value in result.stdout
    assert "Dry run complete. No changes were made." in result.stdout
    assert "\033[" not in result.stdout


def test_uninstall_dry_run_shows_the_impact_panel() -> None:
    result = subprocess.run(
        [
            _shell_interpreter(),
            str(_repo_root() / "scripts" / "uninstall.sh"),
            "--dry-run",
        ],
        cwd=_repo_root(),
        env={**os.environ, "NO_COLOR": "1"},
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "MODELGLOT — UNINSTALL" in result.stdout
    assert "will be removed" in result.stdout
    assert "will be kept" in result.stdout
    assert "Dry run complete. No changes were made." in result.stdout
    assert "\033[" not in result.stdout


def test_wordmark_lines_are_plain_without_color() -> None:
    assert branding.wordmark_lines(False) == list(branding.WORDMARK)


def test_wordmark_lines_use_the_gradient_when_colored() -> None:
    lines = branding.wordmark_lines(True)
    assert len(lines) == len(branding.WORDMARK)
    for line, rgb in zip(lines, branding.GRADIENT, strict=True):
        assert line.startswith("\033[38;2;")
        assert f";{rgb[0]};{rgb[1]};{rgb[2]}m" in line
        assert line.endswith(branding.RESET)


def test_banner_lines_include_the_subtitle() -> None:
    lines = branding.banner_lines(False)
    assert branding.SUBTITLE in lines
    assert lines[0] == branding.WORDMARK[0]


def test_banner_lines_include_the_tagline_and_metadata() -> None:
    lines = branding.banner_lines(
        False, tagline=True, metadata=branding.METADATA, url=branding.URL
    )
    assert branding.TAGLINE in lines
    assert branding.URL in lines
    assert any("AGPL-3.0" in line for line in lines)


def test_paint_is_a_no_op_without_color() -> None:
    assert branding.paint("text", (1, 2, 3), False) == "text"


def test_supports_color_honors_no_color(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NO_COLOR", "1")
    assert branding.supports_color(sys.stdout) is False


def test_print_header_writes_to_the_requested_stream() -> None:
    stream = StringIO()
    branding.print_header(
        "modelglot doctor", detail="diagnostics", stream=stream, enabled=False
    )
    assert stream.getvalue() == "⦿ MODELGLOT DOCTOR diagnostics\n"


def test_print_header_uses_the_failure_tone() -> None:
    stream = StringIO()
    branding.print_header(
        "modelglot — uninstall", tone="fail", stream=stream, enabled=False
    )
    assert stream.getvalue() == "⦿ MODELGLOT — UNINSTALL\n"


def test_print_launch_header_names_the_target() -> None:
    stream = StringIO()
    branding.print_launch_header("Claude Code", stream=stream, enabled=False)
    assert stream.getvalue() == "⦿ MODELGLOT → Claude Code\n"


def test_status_line_aligns_labels() -> None:
    stream = StringIO()
    branding.status_line(
        "Configuration",
        "available",
        status="ok",
        label_width=20,
        stream=stream,
        enabled=False,
    )
    assert stream.getvalue() == "✓ Configuration        available\n"


@pytest.mark.parametrize(
    "status, marker",
    [
        ("ok", branding.OK_MARKER),
        ("warn", branding.WARN_MARKER),
        ("fail", branding.FAIL_MARKER),
    ],
)
def test_status_line_uses_the_expected_marker(status: str, marker: str) -> None:
    stream = StringIO()
    branding.status_line(
        "Configuration", "available", status=status, stream=stream, enabled=False
    )
    assert stream.getvalue() == f"{marker} Configuration available\n"


def test_glyphs_fall_back_to_ascii_for_legacy_encodings() -> None:
    class _AsciiStream(StringIO):
        encoding = "cp1252"

    stream = _AsciiStream()
    branding.status_line(
        "Configuration", "available", status="ok", stream=stream, enabled=False
    )
    branding.print_header("modelglot doctor", stream=stream, enabled=False)
    branding.print_rule(stream=stream, enabled=False)
    branding.print_launch_header("Claude Code", stream=stream, enabled=False)
    output = stream.getvalue()
    assert "\\u" not in output
    assert "✓" not in output
    assert "⦿" not in output
    assert "─" not in output
    assert "→" not in output
    assert "+ Configuration available" in output
