"""Tests for the guided multi-select wizard of the ModelGlot installers."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SHELL_INSTALLER = REPO_ROOT / "scripts" / "install.sh"
POWERSHELL_INSTALLER = REPO_ROOT / "scripts" / "install.ps1"

SHELL_TEXT = SHELL_INSTALLER.read_text(encoding="utf-8")
POWERSHELL_TEXT = POWERSHELL_INSTALLER.read_text(encoding="utf-8")

AGENT_IDS = (
    "claude",
    "codex",
    "pi",
    "opencode",
    "cline",
    "hermes",
    "dsh",
    "grok",
    "muse",
    "aider",
    "agy",
)


def _shell_interpreter() -> str:
    sh = shutil.which("sh")
    if sh is None:
        for candidate in (
            Path(r"C:\Program Files\Git\bin\sh.exe"),
            Path(r"C:\Program Files\Git\usr\bin\sh.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
    pytest.skip("sh is not available on this platform")
    raise AssertionError("unreachable")


def _powershell_interpreter() -> str | None:
    for name in ("pwsh", "powershell"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _shell_function_body(name: str) -> str:
    match = re.search(
        rf"^{re.escape(name)}\(\) \{{\n(?P<body>.*?)^\}}",
        SHELL_TEXT,
        re.DOTALL | re.MULTILINE,
    )
    assert match is not None, f"missing shell function {name}"
    return match.group("body")


def _powershell_function_body(name: str) -> str:
    start = POWERSHELL_TEXT.index(f"function {name}")
    brace_start = POWERSHELL_TEXT.index("{", start)
    depth = 0
    for index, char in enumerate(POWERSHELL_TEXT[brace_start:], start=brace_start):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return POWERSHELL_TEXT[brace_start + 1 : index]
    raise AssertionError(f"unclosed PowerShell function {name}")


def _shell_scenario(answers_file: str) -> str:
    """Build a shell scenario that runs only the wizard selection."""

    return "\n".join(
        [
            SHELL_TEXT.split('\nparse_args "$@"\n', 1)[0],
            f'exec 3<"{answers_file}"',
            "exec 4>&1",
            "find_installed_coding_agent() { return 1; }",
            "wizard_mode=1",
            "install_claude=0",
            "install_codex=0",
            "install_pi=0",
            "install_opencode=0",
            "install_cline=0",
            "install_hermes=0",
            "install_dsh=0",
            "install_grok=0",
            "install_muse=0",
            "install_aider=0",
            "install_agy=0",
            "enable_rtk_headroom=1",
            "enable_cua_driver=1",
            "wizard_select_coding_agents",
            'printf "selection:%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\\n" \\',
            '  "$install_claude" "$install_codex" "$install_pi" "$install_opencode" \\',
            '  "$install_cline" "$install_hermes" "$install_dsh" "$install_grok" \\',
            '  "$install_muse" "$install_aider" "$install_agy"',
            "",
        ]
    )


def _run_shell_wizard(answers: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    answers_file = tmp_path / "answers.txt"
    answers_file.write_text(answers, encoding="utf-8", newline="\n")
    scenario_file = tmp_path / "wizard-scenario.sh"
    scenario_file.write_text(_shell_scenario(answers_file.as_posix()), encoding="utf-8")
    return subprocess.run(
        [_shell_interpreter(), str(scenario_file)],
        text=True,
        capture_output=True,
        cwd=REPO_ROOT,
        timeout=60,
        check=False,
        encoding="utf-8",
        errors="replace",
    )


def test_shell_wizard_lists_every_coding_agent() -> None:
    body = _shell_function_body("wizard_select_coding_agents")
    for agent_id in AGENT_IDS:
        assert agent_id in SHELL_TEXT
    assert "Quali agenti vuoi usare con ModelGlot?" in body
    assert "selezione:" in body


def test_shell_wizard_selects_the_requested_agents(tmp_path: Path) -> None:
    result = _run_shell_wizard("2 5\n", tmp_path)
    assert result.returncode == 0, result.stderr
    assert "selection:0,1,0,0,1,0,0,0,0,0,0" in result.stdout
    assert "Claude Code CLI" in result.stdout
    assert "Cline CLI" in result.stdout


def test_shell_wizard_rejects_an_out_of_range_number(tmp_path: Path) -> None:
    result = _run_shell_wizard("99\n2\n", tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Selezione non valida: 99" in result.stdout
    assert "selection:0,1,0,0,0,0,0,0,0,0,0" in result.stdout


def test_shell_wizard_accepts_an_empty_selection(tmp_path: Path) -> None:
    result = _run_shell_wizard("\n", tmp_path)
    assert result.returncode == 0, result.stderr
    assert (
        "Nessun coding agent selezionato: installerai solo ModelGlot." in result.stdout
    )
    assert "selection:0,0,0,0,0,0,0,0,0,0,0" in result.stdout
    assert "Invio senza numeri = solo ModelGlot (nessun coding agent)" in result.stdout


def test_shell_wizard_accepts_the_all_keyword(tmp_path: Path) -> None:
    result = _run_shell_wizard("all\n", tmp_path)
    assert result.returncode == 0, result.stderr
    assert "selection:1,1,1,1,1,1,1,1,1,1,1" in result.stdout


def test_shell_wizard_keeps_already_installed_agents(tmp_path: Path) -> None:
    scenario = _shell_scenario((tmp_path / "answers.txt").as_posix())
    scenario = scenario.replace(
        "find_installed_coding_agent() { return 1; }",
        'find_installed_coding_agent() { [ "$1" = claude ] && return 0; return 1; }',
    )
    answers_file = tmp_path / "answers.txt"
    answers_file.write_text("2\n", encoding="utf-8", newline="\n")
    scenario_file = tmp_path / "wizard-scenario.sh"
    scenario_file.write_text(scenario, encoding="utf-8")
    result = subprocess.run(
        [_shell_interpreter(), str(scenario_file)],
        text=True,
        capture_output=True,
        cwd=REPO_ROOT,
        timeout=60,
        check=False,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stderr
    assert "selection:1,1,0,0,0,0,0,0,0,0,0" in result.stdout
    assert "Claude Code CLI" in result.stdout


def test_powershell_wizard_lists_every_coding_agent() -> None:
    body = _powershell_function_body("Invoke-CodingAgentWizard")
    for agent_id in AGENT_IDS:
        assert f'Id = "{agent_id}"' in body
    assert "Quali agenti vuoi usare con ModelGlot?" in body
    assert "selezione:" in body


def _run_powershell_wizard(answers: list[str]) -> subprocess.CompletedProcess[str]:
    powershell = _powershell_interpreter()
    if powershell is None:
        pytest.skip("PowerShell is not available on this platform")
    body = _powershell_function_body("Invoke-CodingAgentWizard")
    answer_array = ", ".join(repr(answer) for answer in answers)
    script = f"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$script:Answers = @({answer_array})
$script:AnswerIndex = 0
$script:InstallClaudeCode = $false
$script:InstallCodex = $false
$script:InstallPi = $false
$script:InstallOpenCode = $false
$script:InstallCline = $false
$script:InstallHermes = $false
$script:InstallDsh = $false
$script:InstallGrok = $false
$script:InstallMuse = $false
$script:InstallAider = $false
$script:InstallAgy = $false
function Find-InstalledCodingAgent {{ param([string] $CommandName) return $null }}
function Get-UiTerminalWidth {{ return 80 }}
function Write-UiText {{ param([string] $Text, [string] $Tone = "accent") Write-Host $Text }}
function Write-UiFragment {{ param([string] $Text, [string] $Tone = "accent") [Console]::Out.Write($Text) }}
function Write-UiRow {{
    param([string] $Name, [string] $Status, [string] $Tone = "dim")
    Write-Host ($Name + $Status)
}}
function Read-Host {{
    param([string] $Prompt)
    $answer = $script:Answers[$script:AnswerIndex]
    $script:AnswerIndex += 1
    return $answer
}}
function Invoke-CodingAgentWizard {{{body}}}
Invoke-CodingAgentWizard
Write-Output "selection:$($script:InstallClaudeCode),$($script:InstallCodex),$($script:InstallPi),$($script:InstallOpenCode),$($script:InstallCline),$($script:InstallHermes),$($script:InstallDsh),$($script:InstallGrok),$($script:InstallMuse),$($script:InstallAider),$($script:InstallAgy)"
"""
    return subprocess.run(
        [powershell, "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        encoding="utf-8",
        errors="replace",
    )


_AGENT_ROW = re.compile(r"^\s*\d{1,2}\s{2}\S")


def _agent_rows(output: str) -> list[str]:
    return [line for line in output.splitlines() if _AGENT_ROW.match(line)]


def test_shell_wizard_panel_is_aligned(tmp_path: Path) -> None:
    result = _run_shell_wizard("2 5\n", tmp_path)
    assert result.returncode == 0, result.stderr
    rows = _agent_rows(result.stdout)
    assert len(rows) == 11
    assert len({len(row) for row in rows}) == 1
    assert len({row[:27] for row in rows}) == 11
    assert all(row[27] != " " for row in rows)
    assert result.stdout.isascii()


def test_powershell_wizard_panel_is_aligned() -> None:
    result = _run_powershell_wizard(["2 5"])
    assert result.returncode == 0, result.stderr
    rows = _agent_rows(result.stdout)
    assert len(rows) == 11
    assert len({len(row) for row in rows}) == 1
    assert len({row[:27] for row in rows}) == 11
    assert all(row[27] != " " for row in rows)
    assert result.stdout.isascii()


def test_powershell_wizard_shows_the_agent_requirements() -> None:
    result = _run_powershell_wizard(["2 5"])
    assert result.returncode == 0, result.stderr
    assert "richiede npm" in result.stdout
    assert "richiede Node >= 22.19" in result.stdout
    assert "solo macOS/Linux/WSL" in result.stdout
    assert "richiede CLI >= 1.5.9" in result.stdout


def test_powershell_ui_row_writes_one_line_with_two_tones() -> None:
    powershell = _powershell_interpreter()
    if powershell is None:
        pytest.skip("PowerShell is not available on this platform")
    tones = POWERSHELL_TEXT[
        POWERSHELL_TEXT.index("$script:UiToneRgb = @{") : POWERSHELL_TEXT.index(
            "$script:UiVirtualTerminal = $null"
        )
        + len("$script:UiVirtualTerminal = $null")
    ]
    functions = "\n\n".join(
        f"function {name} {{{_powershell_function_body(name)}}}"
        for name in (
            "Test-UiColorEnabled",
            "Initialize-UiVirtualTerminal",
            "Write-UiText",
            "Write-UiFragment",
            "Write-UiRow",
        )
    )
    script = f"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$env:MODELGLOT_FORCE_COLOR = "1"
{tones}

{functions}

Write-UiRow -Name " 1  Claude Code            " -Status "gia installato" -Tone "ok"
"""
    result = subprocess.run(
        [powershell, "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert len(lines) == 1
    assert "\033[" in lines[0]
    assert "gia installato" in lines[0]
    assert lines[0].endswith("\033[0m")
    assert lines[0].count("\033[") == 4


def test_powershell_wizard_selects_the_requested_agents() -> None:
    result = _run_powershell_wizard(["2 5"])
    assert result.returncode == 0, result.stderr
    assert (
        "selection:False,True,False,False,True,False,False,False,False,False,False"
        in (result.stdout)
    )


def test_powershell_wizard_rejects_an_out_of_range_number() -> None:
    result = _run_powershell_wizard(["99", "2"])
    assert result.returncode == 0, result.stderr
    assert "Selezione non valida: 99" in result.stdout
    assert (
        "selection:False,True,False,False,False,False,False,False,False,False,False"
        in (result.stdout)
    )


def test_powershell_wizard_accepts_an_empty_selection() -> None:
    result = _run_powershell_wizard([""])
    assert result.returncode == 0, result.stderr
    assert (
        "Nessun coding agent selezionato: installerai solo ModelGlot." in result.stdout
    )
    assert (
        "selection:False,False,False,False,False,False,False,False,False,False,False"
        in result.stdout
    )
    assert "Invio senza numeri = solo ModelGlot (nessun coding agent)" in result.stdout


def test_powershell_wizard_accepts_the_all_keyword() -> None:
    result = _run_powershell_wizard(["all"])
    assert result.returncode == 0, result.stderr
    assert (
        "selection:True,True,True,True,True,True,True,True,True,True,True"
        in result.stdout
    )


def test_installers_document_the_wizard_option() -> None:
    assert "--wizard" in SHELL_TEXT
    assert "wizard_mode=1" in SHELL_TEXT
    assert "-Wizard" in POWERSHELL_TEXT
    assert "[switch] $Wizard" in POWERSHELL_TEXT
    assert "$script:WizardMode = $Wizard.IsPresent" in POWERSHELL_TEXT


def test_installers_mark_the_optional_components_as_recommended() -> None:
    assert "Enable RTK + Headroom token optimization? (recommended)" in SHELL_TEXT
    assert "Install recommended Cua Driver computer use? (recommended)" in SHELL_TEXT
    assert "Enable RTK + Headroom token optimization? (recommended)" in POWERSHELL_TEXT
    assert (
        "Install recommended Cua Driver computer use? (recommended)" in POWERSHELL_TEXT
    )


def test_installers_explain_an_empty_selection() -> None:
    for text in (SHELL_TEXT, POWERSHELL_TEXT):
        assert "Invio senza numeri = solo ModelGlot (nessun coding agent)" in text
        assert "Nessun coding agent selezionato: installerai solo ModelGlot." in text
        assert "Nessun coding agent: installerai solo ModelGlot." in text


def test_installers_keep_the_at_least_one_agent_rule_in_the_classic_flow() -> None:
    for text in (SHELL_TEXT, POWERSHELL_TEXT):
        assert "Select at least one coding agent." in text
        assert "No selected coding agent was installed." in text


def test_wizard_empty_selection_marks_an_explicit_modelglot_only_install() -> None:
    assert "modelglot_only=1" in SHELL_TEXT
    assert '"$modelglot_only" -eq 0' in SHELL_TEXT
    assert "$script:ModelGlotOnly = $true" in POWERSHELL_TEXT
    assert "(-not $script:ModelGlotOnly)" in POWERSHELL_TEXT


def test_powershell_installer_stays_ascii_encoded() -> None:
    assert POWERSHELL_INSTALLER.read_bytes().isascii()


def test_windows_update_wrapper_stays_ascii_encoded() -> None:
    wrapper = REPO_ROOT / "scripts" / "update" / "modelglot-update.cmd"
    assert wrapper.read_bytes().isascii()
    assert "MODELGLOT UPDATE" in wrapper.read_text(encoding="utf-8")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
