"""Capture ModelGlot terminal screens and render them as reviewable HTML.

The tool runs every user-facing terminal surface with colors forced on, keeps
the raw ANSI output, and converts it to an HTML page that uses the official
ModelGlot palette. The result is a visual contact sheet that shows what a user
actually sees, so brand regressions are reviewable without a real terminal.

Usage:

    uv run --locked python tools/terminal_ui_capture.py --output build/ui-preview.html
"""

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

BRAND_CYAN = "#22d3ee"
BRAND_VIOLET = "#8b5cf6"
BRAND_TEXT = "#dbe4f5"
BRAND_DIM = "#8ea0c0"
BRAND_DIMMER = "#5c6f92"
BRAND_OK = "#3ddc97"
BRAND_WARN = "#f5b455"
BRAND_FAIL = "#f2708a"
BRAND_BLUE = "#7aa2ff"
BRAND_BG = "#060a15"
BRAND_PANEL = "#0f172a"

_ANSI_PATTERN = re.compile(r"\033\[([0-9;]*)m")
_OTHER_ESCAPES = re.compile(r"\033\[[0-9;?]*[A-LN-Za-ln-z]")

_TONE_RGB = {
    (34, 211, 238): BRAND_CYAN,
    (56, 182, 242): "#38b6f2",
    (106, 157, 245): "#6a9df5",
    (139, 92, 246): BRAND_VIOLET,
    (124, 77, 237): "#7c4ded",
    (140, 160, 192): BRAND_DIM,
    (248, 250, 252): BRAND_TEXT,
    (61, 220, 151): BRAND_OK,
    (245, 180, 85): BRAND_WARN,
    (242, 112, 138): BRAND_FAIL,
    (122, 162, 255): BRAND_BLUE,
}

_BASIC_ANSI = {
    "30": "#1b2740",
    "31": BRAND_FAIL,
    "32": BRAND_OK,
    "33": BRAND_WARN,
    "34": BRAND_BLUE,
    "35": BRAND_VIOLET,
    "36": BRAND_CYAN,
    "37": BRAND_TEXT,
    "90": BRAND_DIMMER,
    "91": BRAND_FAIL,
    "92": BRAND_OK,
    "93": BRAND_WARN,
    "94": BRAND_BLUE,
    "95": BRAND_VIOLET,
    "96": BRAND_CYAN,
    "97": "#f8fafc",
}


@dataclass(frozen=True, slots=True)
class Screen:
    """One captured terminal screen."""

    title: str
    command: str
    output: str
    notes: str = ""


def ansi_to_html(text: str) -> str:
    """Convert ANSI-colored terminal text into styled HTML spans."""

    text = _OTHER_ESCAPES.sub("", text)
    pieces: list[str] = []
    position = 0
    color: str | None = None
    for match in _ANSI_PATTERN.finditer(text):
        chunk = text[position : match.start()]
        if chunk:
            pieces.append(_span(chunk, color))
        position = match.end()
        color = _color_for_codes(match.group(1), color)
    tail = text[position:]
    if tail:
        pieces.append(_span(tail, color))
    return "".join(pieces)


def _span(text: str, color: str | None) -> str:
    escaped = html.escape(text)
    if color is None:
        return escaped
    return f'<span style="color:{color}">{escaped}</span>'


def _color_for_codes(codes: str, current: str | None) -> str | None:
    if not codes or codes == "0":
        return None
    parts = codes.split(";")
    index = 0
    color = current
    while index < len(parts):
        code = parts[index]
        if code == "38" and index + 4 < len(parts) and parts[index + 1] == "2":
            rgb = (int(parts[index + 2]), int(parts[index + 3]), int(parts[index + 4]))
            color = _TONE_RGB.get(rgb, f"rgb({rgb[0]},{rgb[1]},{rgb[2]})")
            index += 5
            continue
        if code in _BASIC_ANSI:
            color = _BASIC_ANSI[code]
        elif code == "0":
            color = None
        index += 1
    return color


def _sh_interpreter() -> str | None:
    found = shutil.which("sh")
    if found:
        return found
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Git"
        / "bin"
        / "sh.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Git"
        / "bin"
        / "sh.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def _powershell_interpreter() -> str | None:
    for name in ("pwsh", "powershell"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _run(command: list[str], *, env: dict[str, str] | None = None) -> tuple[str, str]:
    environment = {**os.environ, **(env or {})}
    try:
        result = subprocess.run(
            command,
            cwd=REPO_ROOT,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"error: {exc}", ""
    return result.stdout, result.stderr


def _capture_python_surface(module_call: str, *, stderr_only: bool = False) -> str:
    code = f"import sys;{module_call};sys.stdout.flush()"
    stdout, stderr = _run(
        [sys.executable, "-c", code],
        env={"MODELGLOT_FORCE_COLOR": "1", "PYTHONIOENCODING": "utf-8"},
    )
    if stderr_only:
        return stderr
    return stdout + stderr


def _powershell_block(text: str, start_marker: str) -> str:
    """Extract a PowerShell function by balancing its braces."""

    start = text.index(start_marker)
    brace_start = text.index("{", start)
    depth = 0
    for index, char in enumerate(text[brace_start:], start=brace_start):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    raise ValueError(f"unclosed PowerShell block {start_marker}")


def _capture_shell_wizard() -> str:
    """Render the POSIX coding-agent wizard panel with colors enabled."""

    sh = _sh_interpreter()
    if sh is None:
        return ""
    text = (REPO_ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    header = text.split('\nparse_args "$@"\n', 1)[0]
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        answers = root / "answers.txt"
        answers.write_text("2 5\n", encoding="utf-8", newline="\n")
        scenario = root / "wizard.sh"
        scenario.write_text(
            "\n".join(
                [
                    header,
                    f'exec 3<"{answers.as_posix()}"',
                    "exec 4>&1",
                    "find_installed_coding_agent() { return 1; }",
                    "wizard_mode=1",
                    "wizard_select_coding_agents",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        for _attempt in range(2):
            stdout, stderr = _run(
                [sh, str(scenario)],
                env={
                    "MODELGLOT_FORCE_COLOR": "1",
                    "LANG": "C.UTF-8",
                    "COLUMNS": "100",
                },
            )
            output = stdout + stderr
            if output:
                return output
    return ""


def _capture_powershell_wizard() -> str:
    """Render the PowerShell coding-agent wizard panel with colors enabled."""

    powershell = _powershell_interpreter()
    if powershell is None:
        return ""
    text = (REPO_ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
    tones_start = text.index("$script:UiToneRgb = @{")
    tones_end = text.index("$script:UiVirtualTerminal = $null")
    tones = text[tones_start : tones_end + len("$script:UiVirtualTerminal = $null")]
    ui_functions = "\n\n".join(
        [
            _powershell_block(text, "function Test-UiColorEnabled {"),
            _powershell_block(text, "function Initialize-UiVirtualTerminal {"),
            _powershell_block(text, "function Write-UiText {"),
            _powershell_block(text, "function Write-UiFragment {"),
            _powershell_block(text, "function Write-UiRow {"),
            _powershell_block(text, "function Get-UiTerminalWidth {"),
            _powershell_block(text, "function Test-UiBlockGlyphs {"),
        ]
    )
    wizard = _powershell_block(text, "function Invoke-CodingAgentWizard {")
    script = f"""[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
{tones}

{ui_functions}

function Find-InstalledCodingAgent {{ param([string] $CommandName) return $null }}
$script:Answers = @("2 5")
$script:AnswerIndex = 0
function Read-Host {{
    param([string] $Prompt)
    $answer = $script:Answers[$script:AnswerIndex]
    $script:AnswerIndex += 1
    return $answer
}}

{wizard}

Invoke-CodingAgentWizard
"""
    stdout, stderr = _run(
        [powershell, "-NoProfile", "-Command", script],
        env={"MODELGLOT_FORCE_COLOR": "1"},
    )
    output = stdout + stderr
    if output:
        return output
    stdout, stderr = _run(
        [powershell, "-NoProfile", "-Command", script],
        env={"MODELGLOT_FORCE_COLOR": "1"},
    )
    return stdout + stderr


def collect_screens() -> list[Screen]:
    """Capture every user-facing terminal surface available on this host."""

    screens: list[Screen] = []
    sh = _sh_interpreter()
    if sh:
        stdout, stderr = _run(
            [sh, "scripts/install.sh", "--dry-run"],
            env={
                "MODELGLOT_FORCE_COLOR": "1",
                "MODELGLOT_INSTALLER_CORE_ONLY": "1",
                "LANG": "C.UTF-8",
                "COLUMNS": "100",
            },
        )
        screens.append(
            Screen(
                title="S1 — install.sh (POSIX, dry run)",
                command="sh scripts/install.sh --dry-run",
                output=stdout + stderr,
                notes="Banner W1 con gradiente officiale, piano di installazione e step.",
            )
        )
        stdout, stderr = _run(
            [sh, "scripts/uninstall.sh", "--dry-run"],
            env={"MODELGLOT_FORCE_COLOR": "1", "LANG": "C.UTF-8", "COLUMNS": "100"},
        )
        screens.append(
            Screen(
                title="S5 — uninstall.sh (POSIX, dry run)",
                command="sh scripts/uninstall.sh --dry-run",
                output=stdout + stderr,
                notes="Header compatto, pannello impatto e step di rimozione.",
            )
        )
    powershell = _powershell_interpreter()
    if powershell:
        stdout, stderr = _run(
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                "scripts/install.ps1",
                "-DryRun",
            ],
            env={
                "MODELGLOT_FORCE_COLOR": "1",
                "MODELGLOT_INSTALLER_CORE_ONLY": "1",
            },
        )
        screens.append(
            Screen(
                title="S1 — install.ps1 (PowerShell, dry run)",
                command="powershell -File scripts/install.ps1 -DryRun",
                output=stdout + stderr,
                notes="Stesso banner del ramo POSIX, con fallback a 16 colori.",
            )
        )
        stdout, stderr = _run(
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                "scripts/uninstall.ps1",
                "-DryRun",
            ],
            env={"MODELGLOT_FORCE_COLOR": "1"},
        )
        screens.append(
            Screen(
                title="S5 — uninstall.ps1 (PowerShell, dry run)",
                command="powershell -File scripts/uninstall.ps1 -DryRun",
                output=stdout + stderr,
                notes="Pannello impatto con impatti separati per rimozione e conservazione.",
            )
        )
    screens.append(
        Screen(
            title="S3 — modelglot-doctor (summary)",
            command="modelglot-doctor",
            output=_capture_python_surface(
                "from modelglot.cli.entrypoints import doctor; doctor([])",
                stderr_only=True,
            ),
            notes="Header, righe di stato e riepilogo con il conteggio esiti.",
        )
    )
    screens.append(
        Screen(
            title="S6 — modelglot-claude (header launcher)",
            command="modelglot-claude",
            output=_capture_python_surface(
                "from modelglot.cli.branding import print_launch_header, print_note;"
                "print_launch_header('Claude Code');"
                "print_note('starting Claude Code…')"
            ),
            notes="Lockup compatto con lockup del marchio.",
        )
    )
    screens.append(
        Screen(
            title="S4 — modelglot-update (header)",
            command="modelglot-update",
            output=_capture_python_surface(
                "from modelglot.cli.branding import print_header;"
                "print_header('modelglot update', detail='1.4.2 → 1.5.0',"
                " tone='violet')"
            ),
            notes="Header di aggiornamento in tono viola.",
        )
    )
    wizard_shell = _capture_shell_wizard()
    if wizard_shell:
        screens.append(
            Screen(
                title="S2 — install.sh --wizard (selezione multipla)",
                command="sh scripts/install.sh --wizard",
                output=wizard_shell,
                notes="Pannello a 60 colonne con stato per agente e input numerico.",
            )
        )
    wizard_powershell = _capture_powershell_wizard()
    if wizard_powershell:
        screens.append(
            Screen(
                title="S2 — install.ps1 -Wizard (selezione multipla)",
                command="powershell -File scripts/install.ps1 -Wizard",
                output=wizard_powershell,
                notes="Stesso pannello del ramo POSIX, reso con lo stesso layout.",
            )
        )
    return screens


def render_html(screens: list[Screen]) -> str:
    """Render the captured screens as one self-contained HTML review page."""

    blocks: list[str] = []
    for screen in screens:
        note = (
            f'<p class="note">{html.escape(screen.notes)}</p>' if screen.notes else ""
        )
        blocks.append(
            f"""
<section class="screen">
  <h2>{html.escape(screen.title)}</h2>
  <p class="cmd"><code>{html.escape(screen.command)}</code></p>
  {note}
  <div class="term"><pre>{ansi_to_html(screen.output)}</pre></div>
</section>"""
        )
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ModelGlot — anteprima delle schermate da terminale</title>
<style>
  :root {{
    --bg:#0b1020; --panel:#0f1626; --line:#233150; --fg:{BRAND_TEXT};
    --dim:{BRAND_DIM}; --dimmer:{BRAND_DIMMER}; --cyan:{BRAND_CYAN}; --violet:{BRAND_VIOLET};
    --mono:"Cascadia Mono","JetBrains Mono","Fira Code",Consolas,"Courier New",monospace;
  }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0; padding:32px 24px 64px; background:var(--bg); color:var(--fg);
    font-family:ui-sans-serif,system-ui,"Segoe UI",Roboto,sans-serif; font-size:15px; line-height:1.55;
  }}
  .wrap {{ max-width:1080px; margin:0 auto; }}
  h1 {{ font-size:25px; margin:0 0 6px; }}
  h2 {{ font-size:18px; margin:38px 0 4px; display:flex; align-items:center; gap:10px; }}
  h2::before {{
    content:""; width:9px; height:9px; border-radius:50%;
    background:linear-gradient(90deg,var(--cyan),var(--violet));
  }}
  p.lead {{ color:var(--dim); margin:0 0 18px; max-width:74ch; }}
  p.cmd {{ font-family:var(--mono); font-size:12px; color:var(--dimmer); margin:0 0 8px; }}
  p.note {{ color:var(--dim); margin:0 0 10px; font-size:13.5px; }}
  .term {{
    background:{BRAND_BG}; border:1px solid #1b2740; border-radius:12px; overflow:hidden;
    box-shadow:0 10px 30px rgba(0,0,0,.45); margin:0 0 8px;
  }}
  .term pre {{
    margin:0; padding:18px 20px; font-family:var(--mono); font-size:12.6px; line-height:1.5;
    color:#c9d6ef; white-space:pre; overflow-x:auto;
  }}
  .std {{
    display:inline-block; font-family:var(--mono); font-size:10.5px; letter-spacing:.08em;
    color:#04121a; background:linear-gradient(90deg,var(--cyan),var(--violet));
    border-radius:99px; padding:2px 10px; font-weight:700;
  }}
</style>
</head>
<body>
<div class="wrap">
  <h1>ModelGlot — anteprima delle schermate da terminale</h1>
  <p class="lead">Cattura reale delle superfici utente, resa con la palette di brand
  (<span class="std">#22d3ee → #8b5cf6</span>). Serve a verificare che ogni script
  usi lo stile previsto dal mockup ufficiale.</p>
  {"".join(blocks)}
</div>
</body>
</html>"""


@dataclass
class _Arguments:
    output: Path = REPO_ROOT / "build" / "terminal-ui-preview.html"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "build" / "terminal-ui-preview.html",
        help="Path of the generated HTML preview.",
    )
    arguments = _Arguments()
    parser.parse_args(argv, namespace=arguments)
    screens = collect_screens()
    if not screens:
        print("error: no terminal surface could be captured", file=sys.stderr)
        return 1
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(render_html(screens), encoding="utf-8")
    print(f"wrote {arguments.output} ({len(screens)} screens)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
