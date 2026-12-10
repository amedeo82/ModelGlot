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
_SH_WORDMARK_VARIANT = re.compile(
    r'^UI_WORDMARK_(?P<variant>COMPACT|ASCII)_(?P<index>\d)="(?P<line>.*)"$'
)
_PS_WORDMARK_LINE = re.compile(r'^\s*"(?P<line>[# ]+)"\s*,?\s*$')
_PS_VARIANT_BLOCK = re.compile(
    r"\$script:UiWordmark(?P<variant>Compact|Ascii) = @\((?P<body>.*?)\n\)",
    re.DOTALL,
)


def _find_powershell_variant(script: str, variant: str) -> re.Match[str] | None:
    for match in _PS_VARIANT_BLOCK.finditer(script):
        if match.group("variant").lower() == variant.lower():
            return match
    return None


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


def _shell_variant(script: str, variant: str) -> list[str]:
    lines = [
        match.group("line").rstrip()
        for match in (_SH_WORDMARK_VARIANT.match(line) for line in script.splitlines())
        if match is not None and match.group("variant") == variant
    ]
    return sorted(_unescape_double_quoted(line) for line in lines)


def _unescape_double_quoted(text: str) -> str:
    return text.replace("\\\\", "\\")


def _powershell_variant(script: str, variant: str) -> list[str]:
    block = _find_powershell_variant(script, variant)
    assert block is not None
    lines = []
    for line in block.group("body").splitlines():
        match = re.match(r'^\s*"(?P<line>.*)"\s*,?\s*$', line)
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
    "script, extract, variant, expected",
    [
        (
            "scripts/install.sh",
            _shell_variant,
            "COMPACT",
            branding.WORDMARK_COMPACT,
        ),
        (
            "scripts/install.ps1",
            _powershell_variant,
            "Compact",
            branding.WORDMARK_COMPACT,
        ),
    ],
)
def test_install_scripts_embed_the_canonical_compact_wordmark(
    script: str,
    extract: Callable[[str, str], list[str]],
    variant: str,
    expected: tuple[str, ...],
) -> None:
    assert extract(_read(script), variant) == sorted(line.rstrip() for line in expected)


@pytest.mark.parametrize(
    "script, extract, variant, expected",
    [
        ("scripts/install.sh", _shell_variant, "ASCII", branding.WORDMARK_ASCII),
        ("scripts/install.ps1", _powershell_variant, "Ascii", branding.WORDMARK_ASCII),
    ],
)
def test_install_scripts_embed_the_canonical_ascii_wordmark(
    script: str,
    extract: Callable[[str, str], list[str]],
    variant: str,
    expected: tuple[str, ...],
) -> None:
    assert extract(_read(script), variant) == sorted(line.rstrip() for line in expected)


@pytest.mark.parametrize(
    "script, pattern",
    [
        ("scripts/install.sh", r'^UI_LOCKUP_LINE="(?P<line>.*)"$'),
        (
            "scripts/install.ps1",
            r"^\$script:UiLockupLine = .*(?P<line>MODELGLOT.*)$",
        ),
    ],
)
def test_install_scripts_embed_the_canonical_lockup_line(
    script: str, pattern: str
) -> None:
    match = re.search(pattern, _read(script), re.MULTILINE)
    assert match is not None
    assert "MODELGLOT" in match.group("line")
    assert "local control plane" in match.group("line")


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
        env={
            **os.environ,
            "NO_COLOR": "1",
            "MODELGLOT_INSTALLER_CORE_ONLY": "1",
            "LC_ALL": "C.UTF-8",
            "LANG": "C.UTF-8",
        },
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


@pytest.mark.parametrize(
    "width, unicode_blocks, expected",
    [
        (120, True, "wordmark"),
        (70, True, "wordmark"),
        (69, True, "compact"),
        (55, True, "compact"),
        (40, True, "compact"),
        (39, True, "lockup"),
        (120, False, "ascii"),
        (50, False, "ascii"),
        (30, False, "lockup"),
    ],
)
def test_select_banner_variant_follows_the_brand_breakpoints(
    width: int, unicode_blocks: bool, expected: str
) -> None:
    assert (
        branding.select_banner_variant(width=width, unicode_blocks=unicode_blocks)
        == expected
    )


def test_banner_variant_lines_return_the_expected_artwork() -> None:
    assert branding.banner_variant_lines("wordmark", False) == list(branding.WORDMARK)
    assert branding.banner_variant_lines("compact", False) == list(
        branding.WORDMARK_COMPACT
    )
    assert branding.banner_variant_lines("ascii", False) == list(
        branding.WORDMARK_ASCII
    )
    lockup = branding.banner_variant_lines("lockup", False)
    assert len(lockup) == 1
    assert "MODELGLOT" in lockup[0]
    assert "local control plane" in lockup[0]


def test_lockup_lockup_line_is_used_by_the_install_scripts() -> None:
    assert branding.LOCKUP_LINE == "⦿ MODELGLOT · local control plane"


def test_force_color_env_is_detected() -> None:
    assert branding.force_color_enabled() is False
    os.environ[branding.FORCE_COLOR_ENV] = "1"
    try:
        assert branding.force_color_enabled() is True
    finally:
        del os.environ[branding.FORCE_COLOR_ENV]


def test_supports_color_honors_force_color_on_a_non_tty_stream() -> None:
    stream = StringIO()
    os.environ[branding.FORCE_COLOR_ENV] = "1"
    try:
        assert branding.supports_color(stream) is True
    finally:
        del os.environ[branding.FORCE_COLOR_ENV]


def test_no_color_wins_over_force_color() -> None:
    stream = StringIO()
    os.environ["NO_COLOR"] = "1"
    os.environ[branding.FORCE_COLOR_ENV] = "1"
    try:
        assert branding.supports_color(stream) is False
    finally:
        del os.environ["NO_COLOR"]
        del os.environ[branding.FORCE_COLOR_ENV]


def test_term_dumb_disables_color() -> None:
    stream = StringIO()
    os.environ["TERM"] = "dumb"
    try:
        assert branding.supports_color(stream) is False
    finally:
        del os.environ["TERM"]


def test_install_scripts_honor_the_force_color_environment_variable() -> None:
    for script in ("scripts/install.sh", "scripts/install.ps1", "scripts/uninstall.sh"):
        assert branding.FORCE_COLOR_ENV in _read(script)


def test_install_scripts_use_the_shared_tone_table() -> None:
    shell = _read("scripts/install.sh")
    assert "ui_tone_color()" in shell
    assert "ui_paint blue" in shell
    assert "ui_paint accent" in shell

    powershell = _read("scripts/install.ps1")
    assert "$script:UiToneRgb" in powershell
    assert "blue   = @(122, 162, 255)" in powershell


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
