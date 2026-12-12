param(
    [string] $Ref = "",
    [switch] $VoiceLocal,
    [string] $TorchBackend = "",
    [switch] $RtkHeadroom,
    [switch] $CuaDriver,
    [switch] $DryRun,
    [switch] $Update,
    [switch] $Wizard,
    [switch] $Help,
    [Parameter(ValueFromRemainingArguments = $true)]
    [object[]] $RemainingArgs = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

# Windows PowerShell started from a PowerShell 7 terminal (as modelglot-update.cmd is) inherits
# pwsh's module paths, then fails to autoload its own built-in modules here and in every
# vendor installer we start. Drop the pwsh paths, as pwsh does when it starts powershell.exe.
if ($PSVersionTable.PSEdition -ne "Core" -and $env:PSModulePath) {
    $env:PSModulePath = @($env:PSModulePath -split ";" | Where-Object {
        $parent = if ($_) { [IO.Path]::GetDirectoryName($_.TrimEnd("\")) }
        -not (
            $parent -and [IO.Path]::GetFileName($_.TrimEnd("\")) -eq "Modules" -and (
                [IO.Path]::GetFileName($parent) -eq "PowerShell" -or
                [IO.File]::Exists((Join-Path $parent "pwsh.exe"))
            )
        )
    }) -join ";"
}

# Filled from the selected release before installation; placeholders are for dry-run.
$PythonRequest = "<release-python>"
$MinUvVersion = "<release-uv-minimum>"
$ClaudeInstallUrl = "https://claude.ai/install.ps1"
$CodexInstallUrl = "https://chatgpt.com/codex/install.ps1"
$PiInstallUrl = "https://pi.dev/install.ps1"
$OpenCodeReleaseBaseUrl = "https://opencode.ai/files/bin"
$script:OriginalOpenCodeSearchPath = ""
$script:UiBlock = [string][char]0x2588
$script:UiWordmark = @(
    "#   #  ###  ####  ##### #      #### #      ###  #####",
    "## ## #   # #   # #     #     #     #     #   #   #",
    "# # # #   # #   # ####  #     # ### #     #   #   #",
    "#   # #   # #   # #     #     #   # #     #   #   #",
    "#   #  ###  ####  ##### #####  ###  #####  ###    #"
) | ForEach-Object { $_ -replace '#', $script:UiBlock }
$script:UiWordmarkCompact = @(
    "#   #  ###      #  ###   #     ####  #     ###  #####",
    "## ## #   #  ## # #   #  #    #   #  #    #   #  #    ",
    "#   #  ###   ####  ####  ###   ###   ###   ###   ### "
) | ForEach-Object { $_ -replace '#', $script:UiBlock }
$script:UiWordmarkAscii = @(
    " __  __           ___     _____   _        ___    _               _____",
    "|  \/  |   ___   |   \   | ____| | |      / __|  | |       ___   |_   _|",
    "| |\/| |  / _ \  | |) |  |  _|   | |     | /  |  | |      / _ \    | |",
    "| |  | | | (_) | |    \  | |___  | |___  | \__|  | |___  | (_) |   | |",
    "|_|  |_|  \___/  |___/   |____|  |____|   \___|  |____|   \___/    |_|"
)
$script:UiLockupLine = "$([string][char]0x29BF) MODELGLOT $([string][char]0x00B7) local control plane"
$script:UiSubtitle = "Open-source local control plane for coding agents and AI clients."
$script:UiMiddleDot = [string][char]0x00B7
$script:UiRuleShort = ([string][char]0x2500) * 2
$script:UiTagline = "Four API protocols $($script:UiMiddleDot) 61 providers $($script:UiMiddleDot) resilient routing $($script:UiMiddleDot) browser sessions $($script:UiMiddleDot) messaging"
$script:UiMetadata = @("AGPL-3.0", "Python 3.14", "12 harnesses")
$script:UiUrl = "https://github.com/amedeo82/ModelGlot"
$script:UiGradient = @(
    @(34, 211, 238),
    @(56, 182, 242),
    @(106, 157, 245),
    @(139, 92, 246),
    @(124, 77, 237)
)
$script:UiToneRgb = @{
    accent = @(34, 211, 238)
    blue   = @(122, 162, 255)
    violet = @(139, 92, 246)
    dim    = @(140, 160, 192)
    white  = @(248, 250, 252)
    ok     = @(61, 220, 151)
    warn   = @(245, 180, 85)
    fail   = @(242, 112, 138)
}
$script:UiToneConsole = @{
    accent = "Cyan"
    blue   = "Blue"
    violet = "Magenta"
    dim    = "DarkGray"
    white  = "White"
    ok     = "Green"
    warn   = "Yellow"
    fail   = "Red"
}
$script:UiVirtualTerminal = $null
$HermesInstallUrl = "https://hermes-agent.nousresearch.com/install.ps1"
$DshMinimumVersion = "0.2.0-rc.2"
$DshPackage = "@deepseek-ai/dsh@latest"
$GrokInstallUrl = "https://x.ai/cli/install.ps1"
$MuseInstallUrl = "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install-muse.ps1"
$AgyInstallUrl = "https://antigravity.google/cli/install.ps1"
$AgyMinimumVersion = "1.5.9"
$RtkVersion = "1.2.1"
$HeadroomPackage = "headroom-ai[mcp]==0.46.0"
$RtkReleaseBaseUrl = "https://github.com/rtk-ai/rtk/releases/download/v$RtkVersion"
$RtkWindowsAssetName = "rtk-x86_64-pc-windows-msvc.zip"
$RtkWindowsAssetSha256 = "08671cb746e779c50dc530eec0114a7cd6cbbd1ea4f66c98dd9f0572f5f96c43"
$UvInstallUrl = "https://astral.sh/uv/install.ps1"
$CuaInstallUrl = "https://cua.ai/driver/install.ps1"
$ModelGlotRepository = "https://github.com/amedeo82/ModelGlot"
$ModelGlotRawBase = "https://raw.githubusercontent.com/amedeo82/ModelGlot"
$ModelGlotGitBase = "$ModelGlotRepository.git"
$ModelGlotMinimumReleaseVersion = "7.0.0"
$script:InstallClaudeCode = $true
$script:InstallCodex = $true
$script:InstallPi = $true
$script:InstallOpenCode = $true
$script:InstallCline = $false
$script:InstallHermes = $true
$script:InstallDsh = $true
$script:InstallGrok = $true
$script:InstallMuse = $true
$script:InstallAider = $true
$script:InstallAgy = $true
$script:PiAvailable = $false
$script:MuseAvailable = $false
$script:EnableRtkHeadroom = $RtkHeadroom.IsPresent
$script:EnableCuaDriver = $CuaDriver.IsPresent
$script:WizardMode = $Wizard.IsPresent
$script:ModelGlotOnly = $false
$script:RtkOwnership = "external"
$script:HeadroomOwnership = "external"
$script:CuaOwnership = "external"
$script:CuaPath = ""
$script:UvToolBin = ""
$ModelGlotInstallVersion = [Environment]::GetEnvironmentVariable("MODELGLOT_INSTALL_VERSION")
$environmentRef = [Environment]::GetEnvironmentVariable("MODELGLOT_INSTALL_REF")
if ($PSBoundParameters.ContainsKey("Ref")) {
    $ModelGlotInstallRef = $Ref
}
elseif ($null -ne $environmentRef) {
    $ModelGlotInstallRef = $environmentRef
}
elseif ($ModelGlotInstallVersion) {
    $ModelGlotInstallRef = ""
}
else {
    $ModelGlotInstallRef = ""
}
$ModelGlotReleasePattern = '\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\z'
$script:InstallLog = ""
$script:InstallLogWarning = $false
$script:InstallSteps = [ordered] @{}
$script:CurrentInstallStep = ""
$script:InstallStepOutcome = "Completed"
$script:InstallerPath = $PSCommandPath
$script:InstallStageNumber = 0
$script:InstallStageCount = 0
$script:ModelGlotVerified = $false
$script:DesktopReady = $false
$script:HeadroomPath = ""
$ModelGlotAppUserModelId = "io.github.amedeo82.modelglot"
$ModelGlotCommands = @(
    "modelglot-desktop",
    "modelglot-server",
    "modelglot-claude",
    "modelglot-codex",
    "modelglot-pi",
    "modelglot-opencode",
    "modelglot-cline",
    "modelglot-hermes",
    "modelglot-dsh",
    "modelglot-grok",
    "modelglot-muse",
    "modelglot-aider",
    "modelglot-agy",
    "modelglot-doctor",
    "modelglot-optimizers",
    "modelglot-cleanup",
    "modelglot-update"
)

function Show-Usage {
    @"
Usage: install.ps1 [options]

Installs or updates ModelGlot and lets you choose which coding agents to install or verify.

Options:
  -Ref REF                Install from a Git branch or tag in this fork's repository.
  -VoiceLocal            Install local Whisper voice transcription support.
  -TorchBackend VALUE    Use a uv PyTorch backend, such as cu130. Requires local voice.
  -RtkHeadroom           Install and configure RTK + Headroom token optimization.
  -CuaDriver             Install the recommended Cua Driver computer use component.
  -Update                Skip when ModelGlot is already this release or newer.
  -DryRun                Print commands without running them.
  -Wizard                Use the guided multi-select panel for coding agents.
  -Help                  Show this help text.
"@
}

function Write-Step {
    param([string] $Message)

    Write-Host ""
    Write-UiText -Text "==> $Message" -Tone "accent"
}

function Test-UiColorEnabled {
    if ($env:NO_COLOR) { return $false }
    if ($env:MODELGLOT_FORCE_COLOR -eq "1") { return $true }
    if ($env:TERM -eq "dumb") { return $false }
    if ([Console]::IsOutputRedirected) { return $false }
    return $true
}

function Initialize-UiVirtualTerminal {
    if ($null -ne $script:UiVirtualTerminal) { return $script:UiVirtualTerminal }
    if ($env:MODELGLOT_FORCE_COLOR -eq "1") {
        $script:UiVirtualTerminal = $true
        return $script:UiVirtualTerminal
    }
    $script:UiVirtualTerminal = $false
    try {
        if (-not ("ModelGlot.Ui.Vt" -as [type])) {
            Add-Type -Namespace "ModelGlot.Ui" -Name "Vt" -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)]
public static extern System.IntPtr GetStdHandle(int nStdHandle);

[System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)]
[return: System.Runtime.InteropServices.MarshalAs(System.Runtime.InteropServices.UnmanagedType.Bool)]
public static extern bool GetConsoleMode(System.IntPtr hConsoleHandle, out uint lpMode);

[System.Runtime.InteropServices.DllImport("kernel32.dll", SetLastError = true)]
[return: System.Runtime.InteropServices.MarshalAs(System.Runtime.InteropServices.UnmanagedType.Bool)]
public static extern bool SetConsoleMode(System.IntPtr hConsoleHandle, uint dwMode);
'@
        }
        $handle = [ModelGlot.Ui.Vt]::GetStdHandle(-11)
        $mode = [uint32]0
        if ([ModelGlot.Ui.Vt]::GetConsoleMode($handle, [ref]$mode)) {
            if (($mode -band 4) -ne 0) {
                $script:UiVirtualTerminal = $true
            }
            else {
                $script:UiVirtualTerminal = [ModelGlot.Ui.Vt]::SetConsoleMode($handle, ($mode -bor 4))
            }
        }
    }
    catch {
        $script:UiVirtualTerminal = $false
    }
    return $script:UiVirtualTerminal
}

function Write-UiText {
    param(
        [Parameter(Mandatory = $true)][string] $Text,
        [string] $Tone = "accent",
        [switch] $ErrorStream
    )

    if (-not (Test-UiColorEnabled)) {
        Write-Host $Text
        return
    }
    if (Initialize-UiVirtualTerminal) {
        $rgb = $script:UiToneRgb[$Tone]
        $escape = [char]27
        $line = "$escape[38;2;$($rgb[0]);$($rgb[1]);$($rgb[2])m$Text$escape[0m"
        if ($ErrorStream) {
            [Console]::Error.WriteLine($line)
        }
        else {
            [Console]::Out.WriteLine($line)
        }
        return
    }
    $consoleColor = $script:UiToneConsole[$Tone]
    if ($ErrorStream) {
        Write-Host $Text -ForegroundColor $consoleColor
    }
    else {
        Write-Host $Text -ForegroundColor $consoleColor
    }
}

function Write-UiCommand {
    param([Parameter(Mandatory = $true)][string] $Text)

    Write-UiText -Text $Text -Tone "dim"
}

function Write-UiFragment {
    param(
        [Parameter(Mandatory = $true)][string] $Text,
        [string] $Tone = "accent"
    )

    if ((-not (Test-UiColorEnabled)) -or (-not (Initialize-UiVirtualTerminal))) {
        [Console]::Out.Write($Text)
        return
    }
    $rgb = $script:UiToneRgb[$Tone]
    $escape = [char]27
    [Console]::Out.Write("$escape[38;2;$($rgb[0]);$($rgb[1]);$($rgb[2])m$Text$escape[0m")
}

function Write-UiRow {
    param(
        [Parameter(Mandatory = $true)][string] $Name,
        [Parameter(Mandatory = $true)][string] $Status,
        [string] $Tone = "dim"
    )

    if ((Test-UiColorEnabled) -and (Initialize-UiVirtualTerminal)) {
        Write-UiFragment -Text $Name -Tone "white"
        Write-UiFragment -Text $Status -Tone $Tone
        [Console]::Out.WriteLine("")
        return
    }
    Write-UiText -Text ($Name + $Status) -Tone $Tone
}

function Get-UiTerminalWidth {
    try {
        $width = $Host.UI.RawUI.WindowSize.Width
        if ($width -gt 0) { return [int]$width }
    }
    catch {
    }
    return 80
}

function Get-UiBannerVariant {
    $width = Get-UiTerminalWidth
    if ($width -lt 40) { return "lockup" }
    if (-not (Test-UiBlockGlyphs)) { return "ascii" }
    if ($width -lt 70) { return "compact" }
    return "wordmark"
}

function Test-UiBlockGlyphs {
    try {
        $encoding = [Console]::OutputEncoding
        if ($null -eq $encoding) { return $true }
        $encoding.GetString([byte[]](0xE2, 0x96, 0x88))
        return $true
    }
    catch {
        return $false
    }
}

function Write-UiBannerArt {
    param([Parameter(Mandatory = $true)][string] $Variant)

    if ($Variant -eq "lockup") {
        Write-UiText -Text $script:UiLockupLine -Tone "accent"
        return
    }
    if ($Variant -eq "ascii") {
        Write-UiText -Text $script:UiWordmarkAscii[0] -Tone "accent"
        Write-UiText -Text $script:UiWordmarkAscii[1] -Tone "accent"
        Write-UiText -Text $script:UiWordmarkAscii[2] -Tone "violet"
        Write-UiText -Text $script:UiWordmarkAscii[3] -Tone "violet"
        Write-UiText -Text $script:UiWordmarkAscii[4] -Tone "violet"
        return
    }
    if ($Variant -eq "compact") {
        Write-UiText -Text $script:UiWordmarkCompact[0] -Tone "accent"
        Write-UiText -Text $script:UiWordmarkCompact[1] -Tone "blue"
        Write-UiText -Text $script:UiWordmarkCompact[2] -Tone "violet"
        return
    }
    $index = 0
    foreach ($line in $script:UiWordmark) {
        $rgb = $script:UiGradient[$index]
        if (Test-UiColorEnabled) {
            $escape = [char]27
            [Console]::Out.WriteLine("$escape[38;2;$($rgb[0]);$($rgb[1]);$($rgb[2])m$line$escape[0m")
        }
        else {
            Write-Host $line
        }
        $index++
    }
}

function Write-UiBanner {
    $versionLabel = if ($ModelGlotInstallVersion) { "v$ModelGlotInstallVersion" } else { "local preview" }
    Write-UiBannerArt -Variant (Get-UiBannerVariant)
    Write-Host ""
    Write-UiText -Text $script:UiSubtitle -Tone "white"
    Write-UiText -Text $script:UiTagline -Tone "dim"
    Write-Host ""
    if (Test-UiColorEnabled) {
        $escape = [char]27
        $dim = "$escape[38;2;140;160;192m"
        $accent = "$escape[38;2;34;211;238m"
        $reset = "$escape[0m"
        $dot = $script:UiMiddleDot
        [Console]::Out.WriteLine(
            "$dim$($script:UiRuleShort)$reset $accent$($script:UiMetadata[0])$reset $dim$dot$reset " +
            "$accent$($script:UiMetadata[1])$reset $dim$dot$reset " +
            "$accent$($script:UiMetadata[2])$reset $dim$dot$reset $accent$versionLabel$reset")
    }
    else {
        $dot = $script:UiMiddleDot
        Write-Host ("{0} {1} {2} {3} {4} {5} {6} {7}" -f $script:UiRuleShort, $script:UiMetadata[0], $dot, $script:UiMetadata[1], $dot, $script:UiMetadata[2], $dot, $versionLabel)
    }
    Write-UiText -Text $script:UiUrl -Tone "dim"
    Write-Host ""
    if ($DryRun) {
        Write-UiText -Text "Dry run: no installation, download or system change will happen." -Tone "warn"
        Write-Host ""
    }
}

function Write-InstallLog {
    param([string] $Message)

    if (-not $script:InstallLog) { return }
    try {
        [IO.File]::AppendAllText($script:InstallLog, "$(Get-Date -Format o) $Message`n", [Text.UTF8Encoding]::new($false))
    }
    catch {
        $script:InstallLog = ""
        if (-not $script:InstallLogWarning) {
            $script:InstallLogWarning = $true
            Write-Warning "Could not write the installer log. Installation will continue. $($_.Exception.Message)"
        }
    }
}

function Initialize-InstallLog {
    if ($DryRun) { return }
    try {
        $directory = Join-Path $env:USERPROFILE ".modelglot\logs"
        [void] [IO.Directory]::CreateDirectory($directory)
        $script:InstallLog = Join-Path $directory ("install-$(Get-Date -Format yyyyMMdd-HHmmss)-$([guid]::NewGuid().ToString('N')).log")
        Write-InstallLog "Starting ModelGlot installer"
    }
    catch {
        $script:InstallLogWarning = $true
        Write-Warning "Could not create the installer log. Installation will continue. $($_.Exception.Message)"
    }
}

function Complete-InstallStep {
    param([string] $Outcome = $script:InstallStepOutcome)

    if (-not $script:CurrentInstallStep) { return }
    $script:InstallSteps[$script:CurrentInstallStep] = $Outcome
    Write-InstallLog "$Outcome`: $script:CurrentInstallStep"
    $script:CurrentInstallStep = ""
}

function Start-InstallStep {
    param([string] $Name, [string] $Message = $Name)

    if ($DryRun) { Write-Step $Message; return }
    if ($script:InstallSteps.Count -eq 0) { return }
    Complete-InstallStep
    $script:CurrentInstallStep = $Name
    $script:InstallStepOutcome = "Completed"
    $script:InstallSteps[$Name] = "Running"
    Write-InstallLog "Starting: $Name"
    if ($script:InstallStageCount -gt 0) {
        $script:InstallStageNumber++
        Write-Host "`n[$($script:InstallStageNumber)/$($script:InstallStageCount)] $Message"
    }
}

function Get-InstallerRetryCommand {
    $options = @()
    $prefix = ""
    $installerRef = "main"
    if ($ModelGlotInstallRef) {
        $installerRef = $ModelGlotInstallRef
        $options += @("-Ref", $ModelGlotInstallRef)
    }
    elseif ($ModelGlotInstallVersion) {
        $prefix = "`$env:MODELGLOT_INSTALL_VERSION = '$ModelGlotInstallVersion'; "
        $installerRef = "v$ModelGlotInstallVersion"
    }
    if ($VoiceLocal) { $options += "-VoiceLocal" }
    if ($TorchBackend) { $options += @("-TorchBackend", $TorchBackend) }
    if ($script:EnableRtkHeadroom) { $options += "-RtkHeadroom" }
    if ($script:EnableCuaDriver) { $options += "-CuaDriver" }
    if ($script:InstallerPath -and (Test-Path -LiteralPath $script:InstallerPath -PathType Leaf)) {
        return $prefix + "& " + (Format-Command $script:InstallerPath $options)
    }
    return $prefix + "& ([scriptblock]::Create((irm '$ModelGlotRawBase/$installerRef/scripts/install.ps1'))) " + (($options | ForEach-Object { Format-Argument $_ }) -join " ")
}

function Show-InstallReport {
    param([bool] $Succeeded, [bool] $Cancelled = $false)

    if ($DryRun) { return }
    if (-not $Succeeded) {
        if ($Cancelled) { Write-Host "`nInstallation cancelled." }
        else { Write-Host "`nInstallation did not finish." }
        foreach ($outcome in @("Completed", "Reused", "Skipped", "Failed", "Cancelled", "Not attempted")) {
            $labels = @($script:InstallSteps.GetEnumerator() | Where-Object { $_.Value -eq $outcome } | ForEach-Object { $_.Key })
            if ($labels.Count -gt 0) { Write-Host "${outcome}: $($labels -join ', ')" }
        }
        Write-Host "Completed changes have been kept. Rerun the installer to try again."
        Write-Host "Retry: $(Get-InstallerRetryCommand)"
        if (-not $Cancelled) { Write-Host "For help, include the terminal error and the installer log." }
    }
    if ($script:InstallLog) { Write-Host "Installer log: $script:InstallLog" }
}

function Write-WindowsLaunchGuidance {
    param([string] $FilePath, [Exception] $Exception, [string] $Stderr = "")

    $policyFailure = $Stderr -match '\(os error (4551|1260)\)'
    for ($cause = $Exception; $null -ne $cause; $cause = $cause.InnerException) {
        if ($cause -is [ComponentModel.Win32Exception] -and $cause.NativeErrorCode -in @(4551, 1260)) {
            $policyFailure = $true
        }
        # Start-Process on Windows PowerShell drops the native error code.
        foreach ($code in @(4551, 1260)) {
            if ($cause.Message.Contains([ComponentModel.Win32Exception]::new($code).Message)) {
                $policyFailure = $true
            }
        }
    }
    if ($policyFailure) {
        $guidance = @"
Windows application policy prevented this command from running: '$FilePath'.
Inspect recent policy events to identify the blocked file, then ask your administrator to allow the required application:
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-CodeIntegrity/Operational'; Id=3077,3089; StartTime=(Get-Date).AddMinutes(-15)} | Format-List TimeCreated,Id,Message
"@
        Write-Host $guidance
        Write-InstallLog $guidance
    }
}

function Test-InteractiveInstaller {
    return (-not [Console]::IsInputRedirected) -and (-not [Console]::IsOutputRedirected)
}

function Read-YesNo {
    param(
        [string] $Prompt,
        [bool] $DefaultYes = $false
    )

    while ($true) {
        $hint = if ($DefaultYes) { "[Y/n]" } else { "[y/N]" }
        $answer = ([string] (Read-Host "$Prompt $hint")).Trim().ToLowerInvariant()
        if ($answer -eq "") {
            return $DefaultYes
        }
        if ($answer -in @("y", "yes")) {
            return $true
        }
        if ($answer -in @("n", "no")) {
            return $false
        }
        Write-Host "Please answer Y or N."
    }
}

function Find-InstalledCodingAgent {
    param([string] $CommandName)

    $originalPath = $env:Path
    try {
        if ($CommandName -eq "opencode" -and $script:OriginalOpenCode) {
            return $script:OriginalOpenCode
        }
        if ($CommandName -in @("pi", "cline", "dsh")) {
            try {
                Add-NpmBinDirectories
            }
            catch {
                # An optional lookup must not prevent choosing other harnesses.
            }
        }
        $command = Get-ApplicationCommand $CommandName
        if (-not $command) {
            if ($CommandName -eq "aider") {
                if ($env:UV_TOOL_BIN_DIR) {
                    Add-PathEntry $env:UV_TOOL_BIN_DIR
                }
                elseif ($env:XDG_BIN_HOME) {
                    Add-PathEntry $env:XDG_BIN_HOME
                }
                elseif ($env:XDG_DATA_HOME) {
                    Add-PathEntry (Join-Path $env:XDG_DATA_HOME "..\bin")
                }
                elseif ($env:USERPROFILE) {
                    Add-PathEntry (Join-Path $env:USERPROFILE ".local\bin")
                }
                $command = Get-ApplicationCommand $CommandName
            }
            elseif ($CommandName -eq "muse") {
                $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
                if (-not [string]::IsNullOrWhiteSpace($userPath)) {
                    $env:Path = "$originalPath$([IO.Path]::PathSeparator)$userPath"
                    $command = Get-ApplicationCommand $CommandName
                }
            }
        }
        if ($CommandName -eq "pi" -and $command -and (-not $DryRun)) {
            if (-not (Test-PiApplication $command)) {
                return $null
            }
        }
        return $command
    }
    finally {
        # Environment variables are process-wide, even inside a function.
        $env:Path = $originalPath
    }
}

function Read-CodingAgentSelection {
    param(
        [string] $CommandName,
        [string] $DisplayName,
        [string] $ModelGlotCommand
    )

    if (Find-InstalledCodingAgent $CommandName) {
        Write-UiText -Text "$DisplayName already installed; will verify." -Tone "dim"
        return $true
    }
    return Read-YesNo -Prompt "Install $DisplayName for ${ModelGlotCommand}?"
}

function Invoke-CodingAgentWizard {
    $agents = @(
        [pscustomobject]@{ Id = "claude"; Label = "Claude Code CLI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "codex"; Label = "Codex CLI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "pi"; Label = "Pi CLI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "opencode"; Label = "OpenCode CLI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "cline"; Label = "Cline CLI"; Requirement = "richiede npm"; RequirementShort = "richiede npm" },
        [pscustomobject]@{ Id = "hermes"; Label = "Hermes Agent CLI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "dsh"; Label = "DeepSeek Harness CLI"; Requirement = "richiede Node >= 22.19"; RequirementShort = "Node >= 22.19" },
        [pscustomobject]@{ Id = "grok"; Label = "Grok Build TUI"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "muse"; Label = "Muse Code CLI"; Requirement = "solo macOS/Linux/WSL"; RequirementShort = "macOS/Linux" },
        [pscustomobject]@{ Id = "aider"; Label = "Aider"; Requirement = ""; RequirementShort = "" },
        [pscustomobject]@{ Id = "agy"; Label = "Antigravity CLI"; Requirement = "richiede CLI >= 1.5.9"; RequirementShort = "CLI >= 1.5.9" }
    )

    # Structural rules stay ASCII so every terminal font keeps the columns aligned.
    if ((Get-UiTerminalWidth) -ge 56) {
        $statusWidth = 24
        $useShortRequirement = $false
    }
    else {
        $statusWidth = 14
        $useShortRequirement = $true
    }
    $panelWidth = 2 + 2 + 22 + 1 + $statusWidth
    $rowFormat = "{0,2}  {1,-22} {2,-$statusWidth}"

    while ($true) {
        Write-Host ""
        Write-UiText -Text "Quali agenti vuoi usare con ModelGlot?" -Tone "white"
        Write-UiText -Text "digita i numeri separati da spazio, poi Invio" -Tone "dim"
        Write-UiText -Text "Invio senza numeri = solo ModelGlot (nessun coding agent)" -Tone "dim"
        Write-UiText -Text ("-" * $panelWidth) -Tone "accent"

        $index = 0
        foreach ($agent in $agents) {
            $index += 1
            $installed = Find-InstalledCodingAgent $agent.Id
            if ($installed) {
                $status = "gia installato"
                $tone = "ok"
            }
            elseif ($agent.Requirement) {
                $status = if ($useShortRequirement) { $agent.RequirementShort } else { $agent.Requirement }
                $tone = "warn"
            }
            else {
                $status = "verra installato"
                $tone = "dim"
            }
            $row = $rowFormat -f $index, $agent.Label, $status
            Write-UiRow -Name $row.Substring(0, 27) -Status $row.Substring(27) -Tone $tone
        }

        Write-UiText -Text ("-" * $panelWidth) -Tone "accent"
        Write-Host ""

        Write-UiFragment -Text "selezione:" -Tone "accent"
        $answer = ([string] (Read-Host " ")).Trim()
        $tokens = @($answer -split "[\s,;]+" | Where-Object { $_ })
        $invalid = $null
        $selectAll = $false
        foreach ($token in $tokens) {
            if ($token -match "^(?i)a|all$") {
                $selectAll = $true
                continue
            }
            $number = 0
            if (-not [int]::TryParse($token, [ref]$number) -or $number -lt 1 -or $number -gt $agents.Count) {
                $invalid = $token
                break
            }
        }
        if ($invalid) {
            Write-UiText -Text "Selezione non valida: $invalid. Usa numeri da 1 a $($agents.Count)." -Tone "warn"
            continue
        }

        $selected = @()
        if ($selectAll) {
            $selected = @($agents | ForEach-Object { $_.Id })
        }
        else {
            foreach ($token in $tokens) {
                $selected += $agents[[int]$token - 1].Id
            }
        }
        foreach ($agent in $agents) {
            if ((Find-InstalledCodingAgent $agent.Id) -and ($selected -notcontains $agent.Id)) {
                $selected += $agent.Id
            }
        }
        if ($selected.Count -eq 0) {
            $script:ModelGlotOnly = $true
            Write-UiText -Text "Nessun coding agent selezionato: installerai solo ModelGlot." -Tone "dim"
        }

        $script:InstallClaudeCode = $selected -contains "claude"
        $script:InstallCodex = $selected -contains "codex"
        $script:InstallPi = $selected -contains "pi"
        $script:InstallOpenCode = $selected -contains "opencode"
        $script:InstallCline = $selected -contains "cline"
        $script:InstallHermes = $selected -contains "hermes"
        $script:InstallDsh = $selected -contains "dsh"
        $script:InstallGrok = $selected -contains "grok"
        $script:InstallMuse = $selected -contains "muse"
        $script:InstallAider = $selected -contains "aider"
        $script:InstallAgy = $selected -contains "agy"
        break
    }
}

function Select-CodingAgents {
    $wizard = Get-Variable -Name "WizardMode" -Scope Script -ErrorAction SilentlyContinue
    if ($wizard -and [bool]$wizard.Value) {
        Invoke-CodingAgentWizard
    }
    else {
        while ($true) {
            $script:InstallClaudeCode = Read-CodingAgentSelection claude "Claude Code CLI" modelglot-claude
            $script:InstallCodex = Read-CodingAgentSelection codex "Codex CLI" modelglot-codex
            $script:InstallPi = Read-CodingAgentSelection pi "Pi CLI" modelglot-pi
            $script:InstallOpenCode = Read-CodingAgentSelection opencode "OpenCode CLI" modelglot-opencode
            $script:InstallCline = Read-CodingAgentSelection cline "Cline CLI" modelglot-cline
            $script:InstallHermes = Read-CodingAgentSelection hermes "Hermes Agent CLI" modelglot-hermes
            $script:InstallDsh = Read-CodingAgentSelection dsh "DeepSeek Harness CLI" modelglot-dsh
            $script:InstallGrok = Read-CodingAgentSelection grok "Grok Build TUI" modelglot-grok
            $script:InstallMuse = Read-CodingAgentSelection muse "Muse Code CLI" modelglot-muse
            $script:InstallAider = Read-CodingAgentSelection aider Aider modelglot-aider
            $script:InstallAgy = Read-CodingAgentSelection agy "Antigravity CLI" modelglot-agy

            if ($script:InstallClaudeCode -or $script:InstallCodex -or $script:InstallPi -or $script:InstallOpenCode -or $script:InstallCline -or $script:InstallHermes -or $script:InstallDsh -or $script:InstallGrok -or $script:InstallMuse -or $script:InstallAider -or $script:InstallAgy) {
                break
            }
            Write-Host "Select at least one coding agent."
        }
    }

    if (-not $script:EnableRtkHeadroom) {
        $script:EnableRtkHeadroom = Read-YesNo `
            -Prompt "Enable RTK + Headroom token optimization? (recommended)" `
            -DefaultYes $false
    }

    if (-not $script:EnableCuaDriver) {
        $script:EnableCuaDriver = Read-YesNo `
            -Prompt "Install recommended Cua Driver computer use? (recommended)" `
            -DefaultYes $true
    }
}

function Format-Argument {
    param([string] $Value)

    if ($Value -match '^[A-Za-z0-9_./:@%+=,\[\]\\-]+$') {
        return $Value
    }

    return "'" + ($Value -replace "'", "''") + "'"
}

function Format-Command {
    param(
        [string] $FilePath,
        [string[]] $Arguments = @()
    )

    $parts = @($FilePath) + $Arguments
    return ($parts | ForEach-Object { Format-Argument ([string] $_) }) -join " "
}

function Invoke-NativeCommand {
    param(
        [string] $FilePath,
        [string[]] $Arguments = @()
    )

    $commandText = Format-Command -FilePath $FilePath -Arguments $Arguments
    Write-UiCommand "+ $commandText"
    if ($DryRun) {
        return
    }

    Write-InstallLog "+ $commandText"
    try {
        $global:LASTEXITCODE = 0
        & $FilePath @Arguments
        $exitCode = $LASTEXITCODE
        Write-InstallLog "Exit code ${exitCode}: $commandText"
        if ($exitCode -ne 0) {
            throw "Command failed with exit code ${exitCode}: $commandText"
        }
    }
    catch {
        Write-InstallLog $_.Exception.Message
        Write-WindowsLaunchGuidance -FilePath $FilePath -Exception $_.Exception
        throw
    }
}

function Invoke-Utf8NativeCapture {
    param(
        [string] $FilePath,
        [string[]] $Arguments = @()
    )

    $commandText = Format-Command -FilePath $FilePath -Arguments $Arguments
    Write-UiCommand "+ $commandText"
    if ($DryRun) { return "" }
    Write-InstallLog "+ $commandText"
    $originalOutputEncoding = [Console]::OutputEncoding
    $originalErrorPreference = $ErrorActionPreference
    try {
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        $ErrorActionPreference = "Continue"
        $global:LASTEXITCODE = $null
        $captured = @(& $FilePath @Arguments 2>&1)
        $exitCode = $LASTEXITCODE
    }
    catch {
        Write-InstallLog $_.Exception.Message
        Write-WindowsLaunchGuidance -FilePath $FilePath -Exception $_.Exception
        throw
    }
    finally {
        [Console]::OutputEncoding = $originalOutputEncoding
        $ErrorActionPreference = $originalErrorPreference
    }
    $output = ($captured | Where-Object { $_ -isnot [Management.Automation.ErrorRecord] } | Out-String).Trim()
    $errors = @($captured | Where-Object { $_ -is [Management.Automation.ErrorRecord] })
    $stderr = ($errors | ForEach-Object { $_.ToString() } | Out-String).Trim()
    Write-InstallLog "Exit code ${exitCode}: $commandText`n$output`n$stderr"
    if ($null -eq $exitCode -or $exitCode -ne 0) {
        $cause = if ($errors.Count) { $errors[0].Exception } else { $null }
        Write-WindowsLaunchGuidance -FilePath $FilePath -Exception $cause -Stderr $stderr
        throw "Command failed with exit code ${exitCode}: $commandText`n$output`n$stderr"
    }

    return $output
}

function Get-ApplicationCommand {
    param([string] $Name)

    $commands = @(Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue)
    if ($commands.Count -eq 0) {
        return $null
    }

    return $commands[0]
}

function Get-PowerShellExecutable {
    param([string] $PowerShellHome = $PSHOME)

    $executableName = if ($PSVersionTable.PSEdition -eq "Core") {
        "pwsh.exe"
    }
    else {
        "powershell.exe"
    }
    $bundledExecutable = Join-Path $PowerShellHome $executableName
    if (Test-Path -LiteralPath $bundledExecutable -PathType Leaf) {
        return $bundledExecutable
    }

    $pathCommand = Get-ApplicationCommand ([IO.Path]::GetFileNameWithoutExtension($executableName))
    if ($pathCommand) {
        return $pathCommand.Source
    }

    throw "Unable to locate a PowerShell executable for the downloaded installer."
}

function Add-PathEntry {
    param([string] $PathEntry)

    if ([string]::IsNullOrWhiteSpace($PathEntry)) {
        return
    }

    $separator = [IO.Path]::PathSeparator
    $entries = @()
    if (-not [string]::IsNullOrEmpty($env:Path)) {
        $entries = $env:Path -split [regex]::Escape([string] $separator)
    }

    if ($entries -notcontains $PathEntry) {
        $env:Path = "$PathEntry$separator$env:Path"
    }
}

function Prioritize-PathEntry {
    param([string] $PathEntry)

    if ([string]::IsNullOrWhiteSpace($PathEntry)) {
        return
    }

    $separator = [IO.Path]::PathSeparator
    $env:Path = "$PathEntry$separator$env:Path"
}

function Add-KnownBinDirectories {
    if (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        Add-PathEntry (Join-Path $env:USERPROFILE ".local\bin")
        Add-PathEntry (Join-Path $env:USERPROFILE ".opencode\bin")
    }
    if ($env:CUA_DRIVER_RS_INSTALL_DIR) {
        Add-PathEntry $env:CUA_DRIVER_RS_INSTALL_DIR
    }
    elseif (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "Programs\Cua\cua-driver\bin")
    }
    if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "hermes\hermes-agent\bin")
    }
    if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "Programs\OpenAI\Codex\bin")
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "pi-node\current")
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "Programs\Muse Code\bin")
        Add-PathEntry (Join-Path $env:LOCALAPPDATA "agy\bin")
    }
    if (-not [string]::IsNullOrWhiteSpace($env:APPDATA)) {
        Add-PathEntry (Join-Path $env:APPDATA "npm")
    }
    if ($env:GROK_BIN_DIR) {
        Add-PathEntry $env:GROK_BIN_DIR
    }
    elseif (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        Add-PathEntry (Join-Path $env:USERPROFILE ".grok\bin")
    }
}

function Add-NpmBinDirectories {
    if ($DryRun) {
        return
    }

    Add-KnownBinDirectories
    $npm = Get-ApplicationCommand "npm"
    if (-not $npm) {
        return
    }

    $prefix = (& $npm.Source prefix -g 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($prefix)) {
        $prefix = (& $npm.Source config get prefix 2>$null | Out-String).Trim()
    }
    if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($prefix)) {
        Add-PathEntry $prefix
    }
}

function Assert-NoModelGlotProcessesRunning {
    $running = @()
    foreach ($commandName in $ModelGlotCommands) {
        $processes = @(Get-Process -Name $commandName -ErrorAction SilentlyContinue)
        foreach ($process in $processes) {
            $running += "$commandName (PID $($process.Id))"
        }
    }

    if ($running.Count -gt 0) {
        throw "ModelGlot is still running ($($running -join ', ')). Stop those processes, then rerun the installer."
    }
}

function Invoke-DownloadedPowerShellInstaller {
    param(
        [string] $Url,
        [string] $Name,
        [switch] $NonInteractive,
        [switch] $ReportsFailureInLastExitCode,
        [string[]] $ScriptArguments = @()
    )

    # Run the script from memory, as each vendor's `irm | iex` does: no temporary
    # file and no execution-policy bypass. The child keeps a vendor `exit` from ending ours.
    # Stop before running anything if the download failed, was empty or isn't PowerShell.
    $command = "try { `$modelglotInstallerText = irm $(Format-Argument $Url) -ErrorAction Stop; " +
        "if ([string]::IsNullOrWhiteSpace(`$modelglotInstallerText)) { throw 'The downloaded $Name installer was empty.' }; " +
        "`$modelglotInstaller = [scriptblock]::Create(`$modelglotInstallerText) } " +
        "catch { [Console]::Error.WriteLine(`$_); exit 1 }; & `$modelglotInstaller"
    if ($ScriptArguments.Count -gt 0) {
        $command += " " + (($ScriptArguments | ForEach-Object { Format-Argument $_ }) -join " ")
    }
    if ($ReportsFailureInLastExitCode) {
        # Run as text, the script sets $LASTEXITCODE on failure instead of exiting.
        $command += "; exit `$LASTEXITCODE"
    }

    if ($DryRun) {
        $prefix = if ($NonInteractive) { "CODEX_NON_INTERACTIVE=1 " } else { "" }
        Write-UiCommand "+ ${prefix}powershell -NoProfile -Command $(Format-Argument $command)"
        return
    }

    $powerShellPath = Get-PowerShellExecutable

    $hadNonInteractive = Test-Path Env:CODEX_NON_INTERACTIVE
    $previousNonInteractive = $env:CODEX_NON_INTERACTIVE
    try {
        if ($NonInteractive) {
            $env:CODEX_NON_INTERACTIVE = "1"
        }
        Invoke-NativeCommand -FilePath $powerShellPath -Arguments @("-NoProfile", "-Command", $command)
    }
    finally {
        if ($hadNonInteractive) {
            $env:CODEX_NON_INTERACTIVE = $previousNonInteractive
        }
        else {
            Remove-Item Env:CODEX_NON_INTERACTIVE -ErrorAction SilentlyContinue
        }
    }
}

function Confirm-Application {
    param(
        [string] $CommandName,
        [string] $DisplayName
    )

    if ($DryRun) {
        Write-UiCommand "+ $CommandName --version"
        return
    }

    $command = Get-ApplicationCommand $CommandName
    if (-not $command) {
        throw "$DisplayName was installed, but '$CommandName' is not available on PATH."
    }
    Write-Host (Invoke-Utf8NativeCapture -FilePath $command.Source -Arguments @("--version"))
}

function Test-PiApplication {
    param($Command)

    try {
        $helpOutput = (& $Command.Source --help 2>$null | Out-String)
    }
    catch {
        return $false
    }
    return (
        $LASTEXITCODE -eq 0 -and
        $helpOutput.Contains("--extension") -and
        $helpOutput.Contains("--models")
    )
}

function Confirm-PiApplication {
    if ($DryRun) {
        Write-UiCommand "+ pi --help (verify --extension and --models support)"
        Write-UiCommand "+ pi --version"
        return
    }

    $command = Get-ApplicationCommand "pi"
    if (-not $command) {
        throw "Pi was installed, but 'pi' is not available on PATH."
    }
    if (-not (Test-PiApplication $command)) {
        throw "The 'pi' command at '$($command.Source)' is not a compatible Pi Coding Agent."
    }
    Write-Host (Invoke-Utf8NativeCapture -FilePath $command.Source -Arguments @("--version"))
}

function Install-Rtk {
    $archiveUrl = "$RtkReleaseBaseUrl/$RtkWindowsAssetName"
    if ($DryRun) {
        Write-UiCommand "+ irm $archiveUrl -OutFile <temporary-archive>"
        Write-UiCommand "+ verify pinned SHA-256 for $RtkWindowsAssetName"
        Write-UiCommand "+ extract and install rtk.exe to ~/.local/bin"
        return
    }

    $temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ("modelglot-rtk-" + [guid]::NewGuid().ToString("N"))
    $archivePath = Join-Path $temporaryRoot $RtkWindowsAssetName
    $extractPath = Join-Path $temporaryRoot "extracted"
    try {
        New-Item -ItemType Directory -Path $temporaryRoot | Out-Null

        Write-UiCommand "+ irm $archiveUrl -OutFile $(Format-Argument $archivePath)"
        Invoke-RestMethod -Uri $archiveUrl -OutFile $archivePath -ErrorAction Stop
        if ((-not (Test-Path -LiteralPath $archivePath -PathType Leaf)) -or ((Get-Item -LiteralPath $archivePath).Length -eq 0)) {
            throw "The RTK release archive was empty."
        }

        $sha256 = [Security.Cryptography.SHA256]::Create()
        $archiveStream = [IO.File]::OpenRead($archivePath)
        try {
            $actualHash = [BitConverter]::ToString($sha256.ComputeHash($archiveStream)).Replace("-", "").ToLowerInvariant()
        }
        finally {
            $archiveStream.Dispose()
            $sha256.Dispose()
        }
        if ($actualHash -ne $RtkWindowsAssetSha256) {
            throw "RTK checksum verification failed for $RtkWindowsAssetName."
        }

        Expand-Archive -LiteralPath $archivePath -DestinationPath $extractPath
        $extractedExecutable = Join-Path $extractPath "rtk.exe"
        if (-not (Test-Path -LiteralPath $extractedExecutable -PathType Leaf)) {
            throw "The verified RTK archive did not contain rtk.exe."
        }

        $installDirectory = Join-Path $env:USERPROFILE ".local\bin"
        New-Item -ItemType Directory -Force -Path $installDirectory | Out-Null
        Copy-Item -LiteralPath $extractedExecutable -Destination (Join-Path $installDirectory "rtk.exe") -Force
    }
    finally {
        if (Test-Path -LiteralPath $temporaryRoot) {
            Remove-Item -LiteralPath $temporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Invoke-RtkCommand {
    param([string[]] $Arguments)

    if ($DryRun) {
        Write-UiCommand "+ RTK_TELEMETRY_DISABLED=1 $(Format-Command -FilePath 'rtk' -Arguments $Arguments)"
        return
    }

    $command = Get-ApplicationCommand "rtk"
    if (-not $command) {
        throw "RTK was installed, but 'rtk' is not available on PATH."
    }

    $hadTelemetryDisabled = Test-Path Env:RTK_TELEMETRY_DISABLED
    $previousTelemetryDisabled = $env:RTK_TELEMETRY_DISABLED
    try {
        $env:RTK_TELEMETRY_DISABLED = "1"
        if ($Arguments[0] -in @("--version", "gain")) {
            Write-Host (Invoke-Utf8NativeCapture -FilePath $command.Source -Arguments $Arguments)
        }
        else {
            Invoke-NativeCommand -FilePath $command.Source -Arguments $Arguments
        }
    }
    finally {
        if ($hadTelemetryDisabled) {
            $env:RTK_TELEMETRY_DISABLED = $previousTelemetryDisabled
        }
        else {
            Remove-Item Env:RTK_TELEMETRY_DISABLED -ErrorAction SilentlyContinue
        }
    }
}

function Ensure-RtkClaudeConfigDirectory {
    $claudeConfigDirectory = $env:CLAUDE_CONFIG_DIR
    if ([string]::IsNullOrWhiteSpace($claudeConfigDirectory)) {
        $claudeConfigDirectory = Join-Path $env:USERPROFILE ".claude"
    }

    if ($DryRun) {
        Write-UiCommand "+ mkdir $(Format-Argument $claudeConfigDirectory)"
        return
    }

    New-Item -ItemType Directory -Force -Path $claudeConfigDirectory | Out-Null
}

function Confirm-RtkApplication {
    if ($DryRun) {
        Invoke-RtkCommand -Arguments @("--version")
        Invoke-RtkCommand -Arguments @("gain")
        return
    }

    $command = Get-ApplicationCommand "rtk"
    if (-not $command) {
        throw "RTK was installed, but 'rtk' is not available on PATH."
    }

    try {
        Invoke-RtkCommand -Arguments @("--version")
        Invoke-RtkCommand -Arguments @("gain")
    }
    catch {
        throw "The 'rtk' command at '$($command.Source)' is not a compatible Rust Token Killer installation. Remove the conflicting command from PATH, then rerun the installer. $($_.Exception.Message)"
    }
}

function Ensure-Rtk {
    if (Get-ApplicationCommand "rtk") {
        $script:RtkOwnership = "external"
        Write-Host "RTK already found on PATH; verifying it without updating it."
    }
    else {
        $script:RtkOwnership = "modelglot-managed"
        Install-Rtk
        Add-KnownBinDirectories
    }

    Confirm-RtkApplication
}

function Configure-RtkForSelectedAgents {
    if (-not $script:EnableRtkHeadroom) {
        return
    }

    Write-Step "Installing and configuring RTK token optimization"
    Ensure-Rtk

    if ($script:InstallClaudeCode) {
        Ensure-RtkClaudeConfigDirectory
        Invoke-RtkCommand -Arguments @("init", "--global", "--auto-patch")
    }
    if ($script:InstallCodex) {
        Invoke-RtkCommand -Arguments @("init", "--global", "--codex")
    }
    if ($script:InstallPi -and $script:PiAvailable) {
        Invoke-RtkCommand -Arguments @("init", "--global", "--agent", "pi")
    }
    if ($script:InstallCline) {
        Write-Host "Optional for each project: cd <project>; `$env:RTK_TELEMETRY_DISABLED='1'; rtk init --agent cline"
    }
}

function Ensure-Headroom {
    $command = Get-ApplicationCommand "headroom"
    if ($command) {
        $script:HeadroomOwnership = "external"
        $script:HeadroomPath = $command.Source
        Write-Host "Headroom already found on PATH; verifying it without updating it."
    }
    else {
        $script:HeadroomOwnership = "modelglot-managed"
        Invoke-NativeCommand -FilePath "uv" -Arguments @("tool", "install", "--python", $PythonRequest, $HeadroomPackage)
        if ($DryRun) {
            $script:HeadroomPath = "<uv-tool-bin>\headroom.exe"
        }
        else {
            $uvCommand = Get-ApplicationCommand "uv"
            $toolBin = Add-UvToolBinDirectory -UvPath $uvCommand.Source
            $command = Get-ApplicationCommand "headroom"
            if (-not $command -or (Split-Path -Parent $command.Source) -ne $toolBin) {
                throw "Headroom installation did not create its command in the uv tool bin directory."
            }
            $script:HeadroomPath = $command.Source
        }
    }
    Invoke-NativeCommand -FilePath $script:HeadroomPath -Arguments @("--version")
    Invoke-NativeCommand -FilePath $script:HeadroomPath -Arguments @("mcp", "install", "--help")
}

function Configure-HeadroomForSelectedAgents {
    # OpenCode registration remains outside this bundle's supported agent scope.
    Write-Host "Headroom setup supports Claude Code, Codex, and Grok. Other selected agents are skipped."
    $agents = @()
    if ($script:InstallClaudeCode) { $agents += "claude" }
    if ($script:InstallCodex) { $agents += "codex" }
    if ($script:InstallGrok) { $agents += "grok" }
    if ($agents.Count -eq 0) {
        Write-Host "Headroom registration skipped: no supported agents selected."
        return
    }
    $previousPath = $env:PATH
    try {
        # Upstream resolves the server executable from PATH.
        $env:PATH = (Split-Path -Parent $script:HeadroomPath) + [IO.Path]::PathSeparator + $env:PATH
        foreach ($agent in $agents) {
            Invoke-NativeCommand -FilePath $script:HeadroomPath -Arguments @("mcp", "install", "--agent", $agent)
        }
    }
    finally {
        $env:PATH = $previousPath
    }
}

function Install-CuaDriver {
    if ($DryRun) {
        Write-UiCommand "+ irm $CuaInstallUrl | iex -NoConnect -NoTest -NoAutoStart"
        return
    }
    Invoke-DownloadedPowerShellInstaller -Url $CuaInstallUrl -Name "Cua Driver" `
        -ScriptArguments @("-NoConnect", "-NoTest", "-NoAutoStart")
}

function Ensure-CuaDriver {
    if (Get-ApplicationCommand "cua-driver") {
        $script:CuaOwnership = "external"
        $script:InstallStepOutcome = "Reused"
        Write-Host "Cua Driver already found on PATH; verifying it without updating it."
    }
    else {
        $script:CuaOwnership = "modelglot-managed"
        Install-CuaDriver
        Add-KnownBinDirectories
    }

    Confirm-Application -CommandName "cua-driver" -DisplayName "Cua Driver"
    $command = Get-ApplicationCommand "cua-driver"
    $script:CuaPath = if ($command) { $command.Source } else { "" }
}

function Add-InstallManifestEntry {
    param(
        [Parameter(Mandatory = $true)][string] $Id,
        [Parameter(Mandatory = $true)][string] $Ownership,
        [Parameter(Mandatory = $true)][string] $Method,
        [Parameter(Mandatory = $true)][string] $Kind,
        [Parameter(Mandatory = $true)][string] $Target
    )

    $line = "{0}`t{1}`t{2}`t{3}`t{4}" -f $Id, $Ownership, $Method, $Kind, $Target
    if ($DryRun) {
        Write-UiCommand "+ append to ~/.modelglot/install-manifest.txt: $line"
        return
    }

    $modelglotHome = Join-Path $env:USERPROFILE ".modelglot"
    if (-not (Test-Path -LiteralPath $modelglotHome)) {
        New-Item -ItemType Directory -Path $modelglotHome -Force | Out-Null
    }
    $manifestPath = Join-Path $modelglotHome "install-manifest.txt"
    $encoding = New-Object System.Text.UTF8Encoding($false)
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        [System.IO.File]::AppendAllText($manifestPath, "# modelglot install manifest v1`n", $encoding)
    }
    [System.IO.File]::AppendAllText($manifestPath, $line + "`n", $encoding)
}

function Record-ExternalInstallComponent {
    param(
        [Parameter(Mandatory = $true)][string] $Id,
        [Parameter(Mandatory = $true)][string] $Method
    )

    Add-InstallManifestEntry -Id $Id -Ownership "external" -Method $Method -Kind "-" -Target "-"
}

function Register-ComponentRecord {
    param(
        [string] $Tool,
        [string] $Method,
        [string] $Path,
        [string] $Ownership,
        [string[]] $ExtraArguments = @()
    )

    if ($DryRun) {
        Write-UiCommand "+ <uv-tool-bin>\modelglot-optimizers register --tool $Tool --ownership $Ownership --path $Path --method $Method $($ExtraArguments -join ' ')"
        return
    }
    if ([string]::IsNullOrWhiteSpace($script:UvToolBin)) {
        $uvCommand = Get-ApplicationCommand "uv"
        if (-not $uvCommand) {
            Write-Host "warning: uv is unavailable; $Tool ownership was not recorded."
            return
        }
        $script:UvToolBin = Add-UvToolBinDirectory -UvPath $uvCommand.Source
    }
    $manager = Get-ApplicationCommand "modelglot-optimizers"
    if (-not $manager) {
        Write-Host "warning: The ModelGlot component manager is unavailable; $Tool ownership was not recorded."
        return
    }
    Invoke-NativeCommand -FilePath $manager.Source -Arguments (
        @("register", "--tool", $Tool, "--ownership", $Ownership, "--path", $Path, "--method", $Method) + $ExtraArguments
    )
}

function Get-RtkConfiguredAgents {
    $agents = @()
    if ($script:InstallClaudeCode) { $agents += "claude" }
    if ($script:InstallCodex) { $agents += "codex" }
    if ($script:InstallPi -and $script:PiAvailable) { $agents += "pi" }
    return $agents
}

function Get-HeadroomConfiguredAgents {
    $agents = @()
    if ($script:InstallClaudeCode) { $agents += "claude" }
    if ($script:InstallCodex) { $agents += "codex" }
    if ($script:InstallGrok) { $agents += "grok" }
    return $agents
}

function Register-RtkRecord {
    if (-not $script:EnableRtkHeadroom) { return }
    $rtkCommand = Get-ApplicationCommand "rtk"
    $rtkPath = if ($rtkCommand) { $rtkCommand.Source } else { "<path-to-rtk>" }
    if ($DryRun) {
        Register-ComponentRecord -Tool "rtk" -Method "github-release" -Path $rtkPath `
            -Ownership $script:RtkOwnership `
            -ExtraArguments (@("--sha256", "<sha256-of-rtk>", "--config") + (Get-RtkConfiguredAgents))
        return
    }
    $rtkSha256 = (Get-FileHash -LiteralPath $rtkPath -Algorithm SHA256).Hash.ToLowerInvariant()
    Register-ComponentRecord -Tool "rtk" -Method "github-release" -Path $rtkPath `
        -Ownership $script:RtkOwnership -ExtraArguments (@("--sha256", $rtkSha256, "--config") + (Get-RtkConfiguredAgents))
}

function Register-HeadroomRecord {
    if (-not $script:EnableRtkHeadroom) { return }
    $headroomPath = if ($script:HeadroomPath) { $script:HeadroomPath } else { "<path-to-headroom>" }
    Register-ComponentRecord -Tool "headroom" -Method "uv-tool" -Path $headroomPath `
        -Ownership $script:HeadroomOwnership -ExtraArguments (@("--python", $PythonRequest, "--config") + (Get-HeadroomConfiguredAgents))
}

function Register-CuaRecord {
    if (-not $script:EnableCuaDriver) { return }
    $cuaPath = if ($script:CuaPath) { $script:CuaPath } else { "<path-to-cua-driver>" }
    $cuaHome = $env:CUA_DRIVER_RS_HOME
    if ([string]::IsNullOrWhiteSpace($cuaHome)) { $cuaHome = Join-Path $env:USERPROFILE ".cua-driver" }
    Register-ComponentRecord -Tool "cua_driver" -Method "cua-installer" -Path $cuaPath `
        -Ownership $script:CuaOwnership -ExtraArguments @("--home", $cuaHome)
}

function Ensure-ClaudeCode {
    $ownership = "modelglot-managed"
    if (Get-ApplicationCommand "claude") {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Claude Code already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        Invoke-DownloadedPowerShellInstaller -Url $ClaudeInstallUrl -Name "Claude Code"
        Add-KnownBinDirectories
    }

    Confirm-Application -CommandName "claude" -DisplayName "Claude Code"

    if ($ownership -eq "modelglot-managed") {
        $command = Get-ApplicationCommand "claude"
        if ($command) {
            Add-InstallManifestEntry -Id "claude-code" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target $command.Source
        }
    }
    else {
        Record-ExternalInstallComponent -Id "claude-code" -Method "vendor-installer"
    }
}

function Ensure-Codex {
    $ownership = "modelglot-managed"
    if (Get-ApplicationCommand "codex") {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Codex already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        Invoke-DownloadedPowerShellInstaller -Url $CodexInstallUrl -Name "Codex" -NonInteractive
        Add-KnownBinDirectories
    }

    Confirm-Application -CommandName "codex" -DisplayName "Codex"

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "codex" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:LOCALAPPDATA "Programs\OpenAI\Codex")
        Add-InstallManifestEntry -Id "codex" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:USERPROFILE ".codex\packages\standalone")
        Add-InstallManifestEntry -Id "codex" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target (Join-Path $env:LOCALAPPDATA "Programs\OpenAI\Codex\bin")
    }
    else {
        Record-ExternalInstallComponent -Id "codex" -Method "vendor-installer"
    }
}

function Ensure-Pi {
    $script:PiAvailable = $false
    Add-NpmBinDirectories
    $existingPi = Get-ApplicationCommand "pi"
    $ownership = "modelglot-managed"
    if ($existingPi -and ($DryRun -or (Test-PiApplication $existingPi))) {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Pi already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        if ($existingPi) {
            Write-Host "The existing 'pi' command at '$($existingPi.Source)' is not Pi Coding Agent; installing Pi."
        }
        Invoke-DownloadedPowerShellInstaller -Url $PiInstallUrl -Name "Pi"
        Add-NpmBinDirectories

        if (-not $DryRun) {
            $currentPi = Get-ApplicationCommand "pi"
            $unchangedIncompatiblePi = (
                $currentPi -and
                $existingPi -and
                $currentPi.Source -eq $existingPi.Source -and
                -not (Test-PiApplication $currentPi)
            )
            if ((-not $currentPi) -or $unchangedIncompatiblePi) {
                $script:InstallStepOutcome = "Skipped"
                Write-Host "Pi was not installed; continuing without it."
                return
            }
        }
    }

    Confirm-PiApplication
    $script:PiAvailable = $true

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "pi" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:USERPROFILE ".pi\agent\install")
        Add-InstallManifestEntry -Id "pi" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:USERPROFILE ".pi\agent\bin")
        Add-InstallManifestEntry -Id "pi" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:LOCALAPPDATA "pi-node\current")
        Add-InstallManifestEntry -Id "pi" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target (Join-Path $env:LOCALAPPDATA "pi-node\current")
    }
    else {
        Record-ExternalInstallComponent -Id "pi" -Method "vendor-installer"
    }
}

function Convert-SemanticVersionOutput {
    param([string] $Output)

    if ([string]::IsNullOrWhiteSpace($Output)) {
        return ""
    }
    if ($Output -match '(?m)^\s*(?:(?:uv|opencode|cline|dsh|node)(?:\s+version)?\s+|Hermes Agent\s+v?|v)?(?<version>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z][0-9A-Za-z.-]*)?)(?:\s+\([^\r\n]*\))?\s*$') {
        return $Matches["version"]
    }
    return ""
}

function Test-SupportedStableVersion {
    param(
        [string] $Version,
        [string] $Minimum
    )

    $parsedVersion = Convert-SemanticVersionOutput $Version
    $parsedMinimum = Convert-SemanticVersionOutput $Minimum
    if ([string]::IsNullOrWhiteSpace($parsedVersion) -or [string]::IsNullOrWhiteSpace($parsedMinimum)) {
        throw "Unable to compare semantic versions."
    }
    if ($parsedVersion.Contains("-")) {
        return $false
    }

    $normalizedVersion = $parsedVersion -replace '\+.*$', ''
    $normalizedMinimum = $parsedMinimum -replace '\+.*$', ''
    return ([version] $normalizedVersion) -ge ([version] $normalizedMinimum)
}

function Read-OpenCodeVersionOutput {
    param([string] $OpenCodePath)

    $temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ("modelglot-opencode-version-" + [guid]::NewGuid().ToString("N"))
    $stdoutPath = Join-Path $temporaryRoot "stdout.txt"
    $stderrPath = Join-Path $temporaryRoot "stderr.txt"
    $process = $null
    try {
        New-Item -ItemType Directory -Path $temporaryRoot | Out-Null
        $process = Start-Process -FilePath $OpenCodePath -ArgumentList @("--version") -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
        # Windows PowerShell needs the handle retained to report the exit code.
        [void] $process.Handle
        if (-not $process.WaitForExit(10000)) {
            & "$env:SYSTEMROOT\System32\taskkill.exe" /PID $process.Id /T /F *> $null
            [void] $process.WaitForExit(5000)
            throw "OpenCode version probe timed out at '$OpenCodePath'."
        }
        if ($process.ExitCode -ne 0) {
            throw "OpenCode version probe failed at '$OpenCodePath' (exit code $($process.ExitCode))."
        }
        return [IO.File]::ReadAllText($stdoutPath)
    }
    finally {
        if ($null -ne $process) { $process.Dispose() }
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Get-OpenCodeVersion {
    param([string] $OpenCodePath)

    $output = Read-OpenCodeVersionOutput $OpenCodePath
    if ($output -match '(?m)^\s*(?:opencode(?:\s+version)?\s+)?v?(?<version>\d+\.\d+\.\d+(?:\+[0-9A-Za-z.-]+)?)\s*$') {
        return $Matches["version"]
    }
    return ""
}

function Get-OpenCodeRtkPlugin {
    $pluginPath = Join-Path $env:USERPROFILE ".config\opencode\plugins\rtk.ts"
    try {
        $plugin = Get-Item -LiteralPath $pluginPath -Force -ErrorAction Stop
    }
    catch [System.Management.Automation.ItemNotFoundException] {
        return $null
    }
    if ($plugin.PSIsContainer -or ($plugin.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Disable or migrate the RTK plugin at '$pluginPath' manually, then rerun the installer."
    }
    # These include the backup's parent; a junction must not redirect either move.
    foreach ($relativePath in @(".config", ".config\opencode", ".config\opencode\plugins")) {
        $parent = Get-Item -LiteralPath (Join-Path $env:USERPROFILE $relativePath) -Force -ErrorAction Stop
        if ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "The RTK plugin directory is linked: '$($parent.FullName)'. Disable or migrate it manually, then rerun the installer."
        }
    }
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $hash = [BitConverter]::ToString($sha256.ComputeHash([IO.File]::ReadAllBytes($pluginPath))).Replace("-", "").ToLowerInvariant()
    }
    finally {
        $sha256.Dispose()
    }
    if ($hash -ne "6530c131946c84892f9522abd68d4e513e1e658d8ddbad1f59388c86ebbcb6bb") {
        throw "The RTK plugin at '$pluginPath' was modified or is unrecognized. Disable or migrate it manually, then rerun the installer."
    }
    return $pluginPath
}

function Get-OpenCodeWindowsAssetName {
    $architecture = $env:PROCESSOR_ARCHITEW6432
    if ([string]::IsNullOrWhiteSpace($architecture)) {
        $architecture = $env:PROCESSOR_ARCHITECTURE
    }
    if ([string]::IsNullOrWhiteSpace($architecture)) {
        $architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    }

    switch ($architecture.ToUpperInvariant()) {
        "ARM64" { return "opencode-windows-arm64.zip" }
        "AMD64" { return "opencode-windows-x64-baseline.zip" }
        "X64" { return "opencode-windows-x64-baseline.zip" }
        "X86_64" { return "opencode-windows-x64-baseline.zip" }
        default { throw "OpenCode does not provide a supported Windows release for architecture '$architecture'." }
    }
}

function Assert-NoOpenCodeProcessesRunning {
    if (@(Get-Process -Name opencode,opencode2 -ErrorAction SilentlyContinue).Count -gt 0) {
        throw "Close OpenCode before replacing its executable or RTK plugin, then rerun the installer."
    }
}

function Install-OpenCode {
    $assetName = Get-OpenCodeWindowsAssetName
    $installDirectory = Join-Path $env:USERPROFILE ".opencode\bin"
    if ($DryRun) {
        Write-UiCommand "+ resolve latest stable OpenCode CLI version 2 and download $assetName"
        Write-UiCommand "+ extract and install opencode.exe to $(Format-Argument $installDirectory)"
        return
    }

    $release = Invoke-RestMethod -Uri "https://opencode.ai/update/api/latest/cli/npm" -ErrorAction Stop
    if ($release.version -isnot [string] -or $release.version -notmatch '^2\.\d+\.\d+$') {
        throw "The OpenCode release channel did not return a stable OpenCode CLI version 2 version."
    }
    $archiveUrl = "$OpenCodeReleaseBaseUrl/$($release.version)/$assetName"

    $temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ("modelglot-opencode-" + [guid]::NewGuid().ToString("N"))
    $archivePath = Join-Path $temporaryRoot $assetName
    $extractPath = Join-Path $temporaryRoot "extracted"
    $temporaryInstallPath = Join-Path $installDirectory (".opencode-" + [guid]::NewGuid().ToString("N") + ".exe")
    try {
        New-Item -ItemType Directory -Path $temporaryRoot | Out-Null
        Write-UiCommand "+ irm $archiveUrl -OutFile $(Format-Argument $archivePath)"
        Invoke-RestMethod -Uri $archiveUrl -OutFile $archivePath -ErrorAction Stop
        if ((-not (Test-Path -LiteralPath $archivePath -PathType Leaf)) -or ((Get-Item -LiteralPath $archivePath).Length -eq 0)) {
            throw "The OpenCode release archive was empty."
        }

        Expand-Archive -LiteralPath $archivePath -DestinationPath $extractPath
        $executables = @(Get-ChildItem -LiteralPath $extractPath -Recurse -File -Filter "opencode.exe")
        if ($executables.Count -ne 1) {
            throw "The OpenCode release archive did not contain exactly one opencode.exe."
        }
        $version = Get-OpenCodeVersion $executables[0].FullName
        if (($version -replace '\+.*$', '') -ne $release.version) {
            throw "The OpenCode archive did not contain the selected stable version $($release.version)."
        }

        New-Item -ItemType Directory -Force -Path $installDirectory | Out-Null
        Copy-Item -LiteralPath $executables[0].FullName -Destination $temporaryInstallPath
        if ((-not (Test-Path -LiteralPath $temporaryInstallPath -PathType Leaf)) -or ((Get-Item -LiteralPath $temporaryInstallPath).Length -eq 0)) {
            throw "The extracted OpenCode executable was empty."
        }
        Assert-NoOpenCodeProcessesRunning
        Move-Item -LiteralPath $temporaryInstallPath -Destination (Join-Path $installDirectory "opencode.exe") -Force
    }
    finally {
        Remove-Item -LiteralPath $temporaryInstallPath -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Get-LatestOpenCodeV1 {
    $metadataPath = [IO.Path]::GetTempFileName()
    try {
        Invoke-RestMethod -Uri "https://registry.npmjs.org/-/package/opencode-ai/dist-tags" -OutFile $metadataPath -TimeoutSec 10 -ErrorAction Stop
        $text = [IO.File]::ReadAllText($metadataPath)
        if ([regex]::Matches($text, '"latest"\s*:').Count -ne 1) {
            throw "The registry must contain exactly one latest tag."
        }
        $version = ($text | ConvertFrom-Json -ErrorAction Stop).latest
        if ($version -isnot [string] -or $version -notmatch '^1\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$' -or [version] $version -lt [version] "1.19.0") {
            throw "The latest tag must be a stable v1 release at or above 1.19.0."
        }
        return $version
    }
    catch {
        throw "Could not discover the latest OpenCode 1 release: $($_.Exception.Message) Upgrade OpenCode manually, then rerun the installer."
    }
    finally {
        Remove-Item -LiteralPath $metadataPath -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-OpenCodeUpgrade {
    param([string] $OpenCodePath, [string] $Target)

    Assert-NoOpenCodeProcessesRunning
    $savedPath = $env:Path
    $savedVersion = $env:VERSION
    try {
        $env:VERSION = $null
        if ($script:OriginalOpenCode -and $script:OriginalOpenCodeSearchPath) {
            # Installer-added directories must not hide a failed upgrade behind another copy.
            $env:Path = $script:OriginalOpenCodeSearchPath
        }
        Invoke-NativeCommand -FilePath $OpenCodePath -Arguments @("upgrade", $Target) | Out-Host
        $command = Get-ApplicationCommand "opencode"
        if (-not $command) { throw "OpenCode is missing from PATH." }
        $version = Get-OpenCodeVersion $command.Source
        if ($Target -eq "--major" -and $version -notmatch '^2\.') {
            throw "Found '$version' at '$($command.Source)' instead of stable OpenCode CLI version 2."
        }
        return [pscustomobject] @{ Command = $command; Version = $version }
    }
    catch {
        throw "OpenCode upgrade $Target failed: $($_.Exception.Message) Finish the official upgrade manually, then rerun the installer."
    }
    finally {
        $env:Path = $savedPath
        $env:VERSION = $savedVersion
    }
}

function Get-OpenCodeInstallState {
    $command = if ($script:OriginalOpenCode) { $script:OriginalOpenCode } else { Get-ApplicationCommand "opencode" }
    $nativePath = Join-Path $env:USERPROFILE ".opencode\bin\opencode.exe"
    $action = "install"
    $version = ""
    if ($command) {
        $version = Get-OpenCodeVersion $command.Source
        if ($version -match '^2\.') {
            $action = "reuse"
        }
        elseif ($version -match '^1\.') {
            $action = "upgrade"
        }
        else {
            throw "OpenCode at '$($command.Source)' is not a recognized stable v1 or v2. Correct that installation, then rerun the installer. See https://opencode.ai/v2/docs/migrate-v1/"
        }
    }
    $pluginPath = Get-OpenCodeRtkPlugin
    if ($action -ne "reuse" -or $pluginPath) {
        Assert-NoOpenCodeProcessesRunning
    }
    if ($action -eq "install") {
        foreach ($target in @((Join-Path $env:USERPROFILE ".opencode"), (Split-Path -Parent $nativePath), $nativePath)) {
            $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
            if ($null -ne $item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "OpenCode installation path is linked: '$target'. Migrate it manually."
            }
        }
    }
    return [pscustomobject] @{ Action = $action; Command = $command; Version = $version; PluginPath = $pluginPath }
}

function Ensure-OpenCode {
    $command = if ($script:OriginalOpenCode) { $script:OriginalOpenCode } else { Get-ApplicationCommand "opencode" }
    $nativePath = Join-Path $env:USERPROFILE ".opencode\bin\opencode.exe"
    if ($DryRun) {
        Write-UiCommand "+ opencode --version"
        Write-Host "Install stable OpenCode CLI version 2 if absent; retain stable v2."
        Write-Host "For v1 below 1.19.0: discover latest stable v1 and run opencode upgrade <latest-v1>, then verify."
        Write-Host "For remaining stable v1 at or above 1.19.0: run opencode upgrade --major, then verify stable v2."
        Write-Host "Check and back up the recognized old OpenCode RTK plugin if present."
        if (-not $command) { Install-OpenCode }
        return
    }

    $state = Get-OpenCodeInstallState
    $pluginPath = $state.PluginPath
    if ($state.Action -eq "install") {
        Install-OpenCode
        Add-KnownBinDirectories
        if ((Get-OpenCodeVersion $nativePath) -notmatch '^2\.') {
            throw "The OpenCode installer did not install stable OpenCode CLI version 2 at '$nativePath'."
        }
    }
    elseif ($state.Action -eq "upgrade") {
        $command = $state.Command
        $version = $state.Version
        if ([version] ($version -replace '\+.*$', '') -lt [version] "1.19.0") {
            $target = Get-LatestOpenCodeV1
            $upgraded = Invoke-OpenCodeUpgrade -OpenCodePath $command.Source -Target $target
            $command = $upgraded.Command
            $version = $upgraded.Version
            if ($version -notmatch '^2\.' -and ($version -replace '\+.*$', '') -ne $target) {
                throw "OpenCode upgrade $target left '$version' at '$($command.Source)'. Finish the official upgrade manually, then rerun the installer."
            }
        }
        if ($version -match '^1\.') {
            $null = Invoke-OpenCodeUpgrade -OpenCodePath $command.Source -Target "--major"
        }
    }
    else {
        if (-not $pluginPath) { $script:InstallStepOutcome = "Reused" }
    }
    # Check the command selected after the installer's PATH additions.
    $command = Get-ApplicationCommand "opencode"
    if (-not $command) { throw "OpenCode is not available on PATH after installation." }
    $version = Get-OpenCodeVersion $command.Source
    if ($version -notmatch '^2\.') {
        throw "OpenCode CLI at '$($command.Source)' is not version 2 (found '$version'). Correct PATH or finish the official upgrade manually, then rerun the installer."
    }
    Write-Host "Verified OpenCode $version at '$($command.Source)'."
    if ($state.Action -eq "install") {
        Add-InstallManifestEntry -Id "opencode" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:USERPROFILE ".opencode\bin")
        Add-InstallManifestEntry -Id "opencode" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target (Join-Path $env:USERPROFILE ".opencode\bin")
    }
    else {
        Record-ExternalInstallComponent -Id "opencode" -Method "vendor-installer"
    }
    if ($pluginPath) {
        $pluginPath = Get-OpenCodeRtkPlugin
        if (-not $pluginPath) { return }
        $backupPath = Join-Path (Split-Path -Parent (Split-Path -Parent $pluginPath)) ("rtk-v1-" + [guid]::NewGuid().ToString("N") + ".bak")
        Assert-NoOpenCodeProcessesRunning
        Move-Item -LiteralPath $pluginPath -Destination $backupPath -ErrorAction Stop
        Write-Host "OpenCode CLI version 2 RTK support is unavailable; the old plugin was saved at '$backupPath'."
    }
}

function Ensure-Cline {
    Add-NpmBinDirectories

    $command = Get-ApplicationCommand "cline"
    $ownership = "modelglot-managed"
    if ($command) {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Cline already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        $npm = Get-ApplicationCommand "npm"
        if (-not $npm) {
            throw "Cline installation requires npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
        }
        Invoke-NativeCommand -FilePath $npm.Source -Arguments @("install", "-g", "cline")
        Add-NpmBinDirectories
    }

    Confirm-Application -CommandName "cline" -DisplayName "Cline"

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "cline" -Ownership "modelglot-managed" -Method "npm-global" -Kind "npm-global" -Target "cline"
    }
    else {
        Record-ExternalInstallComponent -Id "cline" -Method "npm-global"
    }
}

function Confirm-HermesArchitecture {
    $architecture = $env:PROCESSOR_ARCHITEW6432
    if ([string]::IsNullOrWhiteSpace($architecture)) {
        $architecture = $env:PROCESSOR_ARCHITECTURE
    }
    if ([string]::IsNullOrWhiteSpace($architecture)) {
        $architecture = [Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    }
    if ($architecture.ToUpperInvariant() -notin @("ARM64", "AMD64", "X64", "X86_64")) {
        throw "Hermes Agent does not provide a supported Windows release for architecture '$architecture'."
    }
}

function Install-Hermes {
    Confirm-HermesArchitecture
    Invoke-DownloadedPowerShellInstaller `
        -Url $HermesInstallUrl `
        -Name "Hermes Agent" `
        -ReportsFailureInLastExitCode `
        -ScriptArguments @("-NonInteractive")
    Add-KnownBinDirectories
}

function Ensure-Hermes {
    $command = Get-ApplicationCommand "hermes"
    $ownership = "modelglot-managed"
    if ($command) {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Hermes Agent already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        Install-Hermes
    }

    Confirm-Application -CommandName "hermes" -DisplayName "Hermes Agent"

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "hermes" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:LOCALAPPDATA "hermes")
        Add-InstallManifestEntry -Id "hermes" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target (Join-Path $env:LOCALAPPDATA "hermes\hermes-agent\bin")
    }
    else {
        Record-ExternalInstallComponent -Id "hermes" -Method "vendor-installer"
    }
}

function Install-Grok {
    Invoke-DownloadedPowerShellInstaller -Url $GrokInstallUrl -Name "Grok Build"
    Add-KnownBinDirectories
}

function Ensure-Grok {
    $command = Get-ApplicationCommand "grok"
    $ownership = "modelglot-managed"
    $grokBinDirectory = if ($env:GROK_BIN_DIR) { $env:GROK_BIN_DIR } else { Join-Path $env:USERPROFILE ".grok\bin" }
    $grokBinExisted = $false
    if ($command) {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Grok Build already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        $grokBinExisted = Test-Path -LiteralPath $grokBinDirectory
        Install-Grok
    }

    Confirm-Application -CommandName "grok" -DisplayName "Grok Build"

    if ($ownership -eq "modelglot-managed") {
        if (-not $grokBinExisted) {
            Add-InstallManifestEntry -Id "grok" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target $grokBinDirectory
        }
        Add-InstallManifestEntry -Id "grok" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target $grokBinDirectory
    }
    else {
        Record-ExternalInstallComponent -Id "grok" -Method "vendor-installer"
    }
}

function Get-AgyVersion {
    param([string] $AgyPath)

    $output = Invoke-Utf8NativeCapture -FilePath $AgyPath -Arguments @("--version")
    if ($output -notmatch '^\s*(?<version>\d+\.\d+\.\d+(?:\+[0-9A-Za-z.-]+)?)\s*$') {
        throw "Antigravity CLI is present, but 'agy --version' did not return a stable semantic version."
    }
    return $Matches['version']
}

function Ensure-Agy {
    Add-KnownBinDirectories
    $command = Get-ApplicationCommand "agy"
    $ownership = "modelglot-managed"
    if ($DryRun) {
        if ($command) {
            Write-UiCommand "+ agy --version"
            Write-Host "Antigravity CLI >=$AgyMinimumVersion will be preserved; an older version will be upgraded with agy update."
        }
        else {
            Invoke-DownloadedPowerShellInstaller -Url $AgyInstallUrl -Name "Antigravity CLI"
            Write-UiCommand "+ agy --version"
        }
        return
    }
    if ($command) {
        $version = Get-AgyVersion $command.Source
        if (Test-SupportedStableVersion $version $AgyMinimumVersion) {
            $script:InstallStepOutcome = "Reused"
            Write-Host "Antigravity CLI $version already satisfies >=$AgyMinimumVersion; leaving it unchanged."
            Record-ExternalInstallComponent -Id "agy" -Method "vendor-installer"
            return
        }
        Write-Host "Antigravity CLI requires >=$AgyMinimumVersion; upgrading $version to latest."
        $ownership = "external"
    }
    if (@(Get-Process -Name agy -ErrorAction SilentlyContinue).Count -gt 0) {
        throw "Close Antigravity CLI before replacing its executable, then rerun the installer."
    }
    if ($command) {
        Invoke-NativeCommand -FilePath $command.Source -Arguments @("update")
    }
    else {
        Invoke-DownloadedPowerShellInstaller -Url $AgyInstallUrl -Name "Antigravity CLI"
        Add-KnownBinDirectories
    }
    $command = Get-ApplicationCommand "agy"
    if (-not $command) {
        throw "Antigravity CLI was installed, but 'agy' is not available on PATH."
    }
    $version = Get-AgyVersion $command.Source
    if (-not (Test-SupportedStableVersion $version $AgyMinimumVersion)) {
        throw "Antigravity CLI requires >=$AgyMinimumVersion; found $version after installation."
    }
    Write-Host "Verified Antigravity CLI $version."

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "agy" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "delete-path" -Target (Join-Path $env:LOCALAPPDATA "agy")
        Add-InstallManifestEntry -Id "agy" -Ownership "modelglot-managed" -Method "vendor-installer" -Kind "path-entry" -Target (Join-Path $env:LOCALAPPDATA "agy\bin")
    }
    else {
        Record-ExternalInstallComponent -Id "agy" -Method "vendor-installer"
    }
}

function Install-Aider {
    $uvPath = "uv"
    if (-not $DryRun) {
        $uvCommand = Get-ApplicationCommand "uv"
        if (-not $uvCommand) {
            throw "Aider installation requires the verified uv command, but it is not available on PATH."
        }
        $uvPath = $uvCommand.Source
    }

    Invoke-NativeCommand -FilePath $uvPath -Arguments @(
        "tool",
        "install",
        "--force",
        "--python",
        "python3.12",
        "--with",
        "pip",
        "aider-chat@latest"
    )
}

function Add-UvToolBinDirectory {
    param([string] $UvPath)

    $toolBin = Invoke-Utf8NativeCapture -FilePath $UvPath -Arguments @("tool", "dir", "--bin")
    if ([string]::IsNullOrWhiteSpace($toolBin)) {
        throw "uv returned an empty tool bin directory."
    }

    Add-PathEntry $toolBin
    return $toolBin
}

function Ensure-Aider {
    $command = Get-ApplicationCommand "aider"
    $ownership = "modelglot-managed"
    if ((-not $command) -and (-not $DryRun)) {
        $uvCommand = Get-ApplicationCommand "uv"
        if (-not $uvCommand) {
            throw "Aider installation requires the verified uv command, but it is not available on PATH."
        }
        $null = Add-UvToolBinDirectory -UvPath $uvCommand.Source
        $command = Get-ApplicationCommand "aider"
    }

    if ($command) {
        $script:InstallStepOutcome = "Reused"
        Write-Host "Aider already found on PATH; verifying it."
        $ownership = "external"
    }
    else {
        Install-Aider
    }

    Confirm-Application -CommandName "aider" -DisplayName "Aider"

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "aider" -Ownership "modelglot-managed" -Method "uv-tool" -Kind "uv-tool" -Target "aider-chat"
    }
    else {
        Record-ExternalInstallComponent -Id "aider" -Method "uv-tool"
    }
}

function Ensure-Muse {
    $script:MuseAvailable = $false
    $museRoot = Join-Path $env:LOCALAPPDATA "Programs\Muse Code"
    $museRecord = Join-Path $museRoot ".modelglot-muse-install.json"
    $existingMuse = Find-InstalledCodingAgent "muse"
    Invoke-DownloadedPowerShellInstaller -Url $MuseInstallUrl -Name "Muse Code"
    Add-KnownBinDirectories
    $commandName = "muse"
    if (-not $DryRun) {
        $command = Find-InstalledCodingAgent "muse"
        if (-not $command) {
            throw "Muse Code was installed, but 'muse' is not available on PATH."
        }
        $commandName = $command.Source
    }
    Confirm-Application -CommandName $commandName -DisplayName "Muse Code"
    $script:MuseAvailable = $true

    $ownership = "external"
    if (Test-Path -LiteralPath $museRecord -PathType Leaf) {
        $ownership = "modelglot-managed"
    }
    elseif ($DryRun -and -not $existingMuse) {
        $ownership = "modelglot-managed"
    }

    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "muse" -Ownership "modelglot-managed" -Method "native-installer" -Kind "delete-path" -Target $museRoot
        Add-InstallManifestEntry -Id "muse" -Ownership "modelglot-managed" -Method "native-installer" -Kind "path-entry" -Target (Join-Path $museRoot "bin")
    }
    else {
        Record-ExternalInstallComponent -Id "muse" -Method "native-installer"
    }
}

function Get-DshVersion {
    param([string] $DshPath)

    $output = Invoke-Utf8NativeCapture -FilePath $DshPath -Arguments @("--version")
    if ($output -notmatch '(?m)^\s*(?:dsh\s+)?v?(?<version>(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?)\s*$') {
        throw "DeepSeek Harness is present, but 'dsh --version' did not return a semantic version."
    }
    return $Matches['version']
}

function Test-DshVersion {
    param([string] $Version)

    $versionParts = ($Version -replace '\+.*$', '') -split '-', 2
    $minimumParts = $DshMinimumVersion -split '-', 2
    if ($versionParts[0] -notmatch '^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$') {
        return $false
    }
    $preview = @()
    if ($versionParts.Count -gt 1) {
        $preview = @($versionParts[1] -split '\.')
        foreach ($part in $preview) {
            if ($part -notmatch '^[0-9A-Za-z-]+$' -or $part -match '^0[0-9]+$') { return $false }
        }
    }
    $release = [version] $versionParts[0]
    $minimum = [version] $minimumParts[0]
    if ($release -ne $minimum) { return $release -gt $minimum }
    if ($preview.Count -eq 0) { return $true }
    $floor = @($minimumParts[1] -split '\.')
    for ($index = 0; $index -lt [Math]::Min($preview.Count, $floor.Count); $index++) {
        $part = $preview[$index]
        $base = $floor[$index]
        if ($part -ceq $base) { continue }
        $numeric = $part -match '^[0-9]+$'
        $baseNumeric = $base -match '^[0-9]+$'
        if ($numeric -and $baseNumeric) {
            if ($part.Length -ne $base.Length) { return $part.Length -gt $base.Length }
        }
        elseif ($numeric -ne $baseNumeric) { return $baseNumeric }
        return [string]::CompareOrdinal($part, $base) -gt 0
    }
    return $preview.Count -ge $floor.Count
}

function Get-DshNodeVersion {
    param([string] $NodePath)

    $output = Invoke-Utf8NativeCapture -FilePath $NodePath -Arguments @("--version")
    $version = Convert-SemanticVersionOutput $output
    if ([string]::IsNullOrWhiteSpace($version)) {
        throw "DeepSeek Harness requires a readable Node.js version."
    }
    return $version
}

function Test-DshNodeVersion {
    param([string] $Version)

    try {
        $parsed = [version] (($Version -replace '^v', '') -replace '[-+].*$', '')
    }
    catch {
        return $false
    }
    return (
        (($parsed.Major -eq 22) -and ($parsed.Minor -ge 19)) -or
        ($parsed.Major -ge 24)
    )
}

function Test-DshToolchain {
    $node = Get-ApplicationCommand "node"
    $npm = Get-ApplicationCommand "npm"
    if ((-not $node) -or (-not $npm)) {
        return $false
    }
    try {
        return (Test-DshNodeVersion -Version (Get-DshNodeVersion $node.Source))
    }
    catch {
        return $false
    }
}

function Confirm-DshToolchain {
    $node = Get-ApplicationCommand "node"
    if (-not $node) {
        throw "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0 and npm. Install Node.js, then rerun the installer."
    }
    $npm = Get-ApplicationCommand "npm"
    if (-not $npm) {
        throw "DeepSeek Harness requires npm. Install npm, then rerun the installer."
    }
    $version = Get-DshNodeVersion $node.Source
    if (-not (Test-DshNodeVersion $version)) {
        throw "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0; found Node.js $version."
    }
    return $npm.Source
}

function Confirm-DshApplication {
    if ($DryRun) {
        Write-UiCommand "+ dsh --version"
        return
    }

    $command = Get-ApplicationCommand "dsh"
    if (-not $command) {
        throw "DeepSeek Harness was installed, but 'dsh' is not available on PATH."
    }
    $version = Get-DshVersion $command.Source
    if (-not (Test-DshVersion $version)) {
        throw "DeepSeek Harness requires >=$DshMinimumVersion; found $version after installation."
    }
    Write-Host "Verified DeepSeek Harness $version."
}

function Install-Dsh {
    $npmPath = Confirm-DshToolchain
    Invoke-NativeCommand -FilePath $npmPath -Arguments @("install", "-g", $DshPackage)
    Add-NpmBinDirectories
}

function Ensure-Dsh {
    Add-NpmBinDirectories

    if ($DryRun) {
        if (Get-ApplicationCommand "dsh") {
            Write-UiCommand "+ dsh --version"
            Write-Host "DeepSeek Harness >=$DshMinimumVersion will be preserved; an older version will be upgraded to latest."
        }
        else {
            $node = Get-ApplicationCommand "node"
            $npm = Get-ApplicationCommand "npm"
            if ((-not $node) -or (-not $npm)) {
                throw "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0 and npm. Install Node.js, then rerun the installer."
            }
            $npmPath = $npm.Source
            Write-UiCommand "+ $(Format-Command -FilePath $npmPath -Arguments @('install', '-g', $DshPackage))"
        }
        Confirm-DshApplication
        return
    }

    [void] (Confirm-DshToolchain)
    $command = Get-ApplicationCommand "dsh"
    $ownership = "modelglot-managed"
    if ($command) {
        $version = Get-DshVersion $command.Source
        if (Test-DshVersion $version) {
            $script:InstallStepOutcome = "Reused"
            Write-Host "DeepSeek Harness $version already satisfies >=$DshMinimumVersion; leaving it unchanged."
            Record-ExternalInstallComponent -Id "dsh" -Method "npm-global"
            return
        }
        Write-Host "DeepSeek Harness requires >=$DshMinimumVersion; upgrading $version to latest."
        Record-ExternalInstallComponent -Id "dsh" -Method "npm-global"
        $ownership = "external"
    }

    Install-Dsh
    Confirm-DshApplication
    if ($ownership -eq "modelglot-managed") {
        Add-InstallManifestEntry -Id "dsh" -Ownership "modelglot-managed" -Method "npm-global" -Kind "npm-global" -Target "@deepseek-ai/dsh"
    }
}

function Confirm-SelectedPrerequisites {
    if ($DryRun) { return }
    # Pi can bootstrap Node/npm before the dependent agents are installed.
    $installingPi = $script:InstallPi -and -not (Find-InstalledCodingAgent "pi")
    if (-not $installingPi) {
        if ($script:InstallDsh) { [void] (Confirm-DshToolchain) }
        if ($script:InstallCline -and -not (Get-ApplicationCommand "cline") -and -not (Get-ApplicationCommand "npm")) {
            throw "Cline installation requires npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
        }
    }
    if ($script:InstallHermes -and -not (Get-ApplicationCommand "hermes")) { Confirm-HermesArchitecture }
    if ($script:InstallOpenCode) {
        $state = Get-OpenCodeInstallState
        if ($state.Action -eq "install") { [void] (Get-OpenCodeWindowsAssetName) }
    }
}

function Ensure-SelectedCodingAgents {
    if ($script:InstallClaudeCode) {
        Start-InstallStep "Claude Code" "Ensuring Claude Code is installed"
        Ensure-ClaudeCode
    }

    if ($script:InstallCodex) {
        Start-InstallStep "Codex" "Ensuring Codex is installed"
        Ensure-Codex
    }

    if ($script:InstallPi) {
        Start-InstallStep "Pi" "Checking or installing Pi"
        Ensure-Pi
    }

    if ($script:InstallOpenCode) {
        Start-InstallStep "OpenCode" "Ensuring OpenCode is installed"
        Ensure-OpenCode
    }

    if ($script:InstallCline) {
        Start-InstallStep "Cline" "Ensuring Cline CLI is installed"
        Ensure-Cline
    }

    if ($script:InstallHermes) {
        Start-InstallStep "Hermes" "Ensuring Hermes Agent is installed"
        Ensure-Hermes
    }

    if ($script:InstallDsh) {
        Start-InstallStep "DeepSeek Harness" "Ensuring DeepSeek Harness is installed"
        Ensure-Dsh
    }

    if ($script:InstallGrok) {
        Start-InstallStep "Grok" "Ensuring Grok Build is installed"
        Ensure-Grok
    }

    if ($script:InstallMuse) {
        Start-InstallStep "Muse" "Ensuring Muse Code is installed"
        Ensure-Muse
    }

    if ($script:InstallAider) {
        Start-InstallStep "Aider" "Ensuring Aider is installed"
        Ensure-Aider
    }

    if ($script:InstallAgy) {
        Start-InstallStep "Antigravity CLI" "Ensuring Antigravity CLI is installed"
        Ensure-Agy
    }

    if ((-not $script:ModelGlotOnly) -and (-not $script:InstallClaudeCode) -and (-not $script:InstallCodex) -and (-not $script:PiAvailable) -and (-not $script:InstallOpenCode) -and (-not $script:InstallCline) -and (-not $script:InstallHermes) -and (-not $script:InstallDsh) -and (-not $script:InstallGrok) -and (-not $script:MuseAvailable) -and (-not $script:InstallAider) -and (-not $script:InstallAgy)) {
        throw "No selected coding agent was installed. Re-run the installer and choose at least one."
    }
}

function Get-UvVersion {
    param([string] $UvPath)

    $output = Invoke-Utf8NativeCapture -FilePath $UvPath -Arguments @("--version")
    $version = Convert-SemanticVersionOutput $output
    if ([string]::IsNullOrWhiteSpace($version)) {
        throw "uv is present, but 'uv --version' did not return a valid version."
    }

    return $version
}

function Confirm-Uv {
    if ($DryRun) {
        Write-UiCommand "+ uv --version"
        return
    }

    $uvCommand = Get-ApplicationCommand "uv"
    if (-not $uvCommand) {
        throw "uv was installed, but it is not available on PATH."
    }

    $version = Get-UvVersion $uvCommand.Source
    if (-not (Test-SupportedStableVersion -Version $version -Minimum $MinUvVersion)) {
        throw "Stable uv $MinUvVersion or newer is required; found uv $version after installation."
    }
    Write-Host "Verified uv $version."
}

function Get-UvInstallBinDirectory {
    $forceInstallDirectory = if (-not [string]::IsNullOrWhiteSpace($env:UV_INSTALL_DIR)) {
        $env:UV_INSTALL_DIR
    }
    elseif (-not [string]::IsNullOrWhiteSpace($env:UV_UNMANAGED_INSTALL)) {
        $env:UV_UNMANAGED_INSTALL
    }
    else {
        $null
    }

    if (-not [string]::IsNullOrWhiteSpace($forceInstallDirectory)) {
        $cargoHome = if (-not [string]::IsNullOrWhiteSpace($env:CARGO_HOME)) {
            $env:CARGO_HOME
        }
        elseif (-not [string]::IsNullOrWhiteSpace($HOME)) {
            Join-Path $HOME ".cargo"
        }
        else {
            $null
        }
        if ($cargoHome -and $forceInstallDirectory.Replace("\\", "\") -eq $cargoHome) {
            return Join-Path $forceInstallDirectory "bin"
        }
        return $forceInstallDirectory
    }
    if (-not [string]::IsNullOrWhiteSpace($env:XDG_BIN_HOME)) {
        return $env:XDG_BIN_HOME
    }
    if (-not [string]::IsNullOrWhiteSpace($env:XDG_DATA_HOME)) {
        return Join-Path $env:XDG_DATA_HOME "..\bin"
    }
    if (-not [string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        return Join-Path $env:USERPROFILE ".local\bin"
    }

    throw "Could not determine where the standalone uv installer places uv."
}

function Ensure-Uv {
    if ($DryRun) {
        if (Get-ApplicationCommand "uv") {
            Write-UiCommand "+ uv --version"
            Write-UiText -Text "A compatible existing uv will be left unchanged; an obsolete one will be replaced by the standalone installer." -Tone "dim"
        }
        else {
            Write-UiText -Text "uv is not installed; the current standalone uv would be installed." -Tone "dim"
            Invoke-DownloadedPowerShellInstaller -Url $UvInstallUrl -Name "uv"
            Confirm-Uv
        }
        return
    }

    $uvCommand = Get-ApplicationCommand "uv"
    $uvOwnership = "modelglot-managed"
    if ($uvCommand) {
        $version = Get-UvVersion $uvCommand.Source
        if (Test-SupportedStableVersion -Version $version -Minimum $MinUvVersion) {
            $script:InstallStepOutcome = "Reused"
            Write-Host "uv $version already satisfies >=$MinUvVersion; leaving it unchanged."
            Record-ExternalInstallComponent -Id "uv" -Method "standalone-installer"
            return
        }
        Write-Host "uv $version does not satisfy stable >=$MinUvVersion; installing the current standalone uv."
        $uvOwnership = "external"
    }
    else {
        Write-Host "uv is not installed; installing the current standalone uv."
    }

    Invoke-DownloadedPowerShellInstaller -Url $UvInstallUrl -Name "uv"
    $uvBinDirectory = Get-UvInstallBinDirectory
    Prioritize-PathEntry $uvBinDirectory
    Confirm-Uv

    if ($uvOwnership -eq "modelglot-managed") {
        foreach ($executableName in @("uv.exe", "uvx.exe", "uvw.exe")) {
            Add-InstallManifestEntry -Id "uv" -Ownership "modelglot-managed" -Method "standalone-installer" -Kind "delete-path" -Target (Join-Path $uvBinDirectory $executableName)
        }
        foreach ($receiptPath in @(
            (Join-Path $env:APPDATA "uv\uv-receipt.json"),
            (Join-Path $env:LOCALAPPDATA "uv\uv-receipt.json")
        )) {
            if (Test-Path -LiteralPath $receiptPath -PathType Leaf) {
                Add-InstallManifestEntry -Id "uv" -Ownership "modelglot-managed" -Method "standalone-installer" -Kind "delete-path" -Target $receiptPath
            }
        }
    }
}

function Get-PackageSpec {
    $spec = if ($VoiceLocal) { "modelglot[voice_local]" } else { "modelglot" }
    if ($ModelGlotInstallRef) {
        return "$spec @ git+$ModelGlotGitBase@$ModelGlotInstallRef"
    }
    if ($ModelGlotInstallVersion) { $spec += "==$ModelGlotInstallVersion" }
    elseif ($DryRun) { $spec += "==<selected-release>" }
    return $spec
}

function Install-ModelGlot {
    Assert-NoModelGlotProcessesRunning
    $packageSpec = Get-PackageSpec
    $arguments = @(
        "tool",
        "install",
        "--refresh-package",
        "modelglot",
        "--python",
        $PythonRequest
    )
    if (-not [string]::IsNullOrWhiteSpace($TorchBackend)) {
        $arguments += @("--torch-backend", $TorchBackend)
    }
    $arguments += $packageSpec

    $uvPath = "uv"
    if (-not $DryRun) {
        $uvCommand = Get-ApplicationCommand "uv"
        if (-not $uvCommand) {
            throw "uv is not available for the ModelGlot installation."
        }
        $uvPath = $uvCommand.Source
    }
    Invoke-NativeCommand -FilePath $uvPath -Arguments $arguments
}

function Export-ModelGlotDesktopIcon {
    param(
        [string] $DesktopCommand,
        [string] $IconPath
    )

    $arguments = @("--export-icon", $IconPath)
    $commandText = Format-Command -FilePath $DesktopCommand -Arguments $arguments
    Write-UiCommand "+ $commandText"
    if ($DryRun) {
        return
    }

    # PowerShell does not wait when directly invoking a Windows GUI executable.
    $process = Start-Process `
        -FilePath $DesktopCommand `
        -ArgumentList @("--export-icon", ('"' + $IconPath + '"')) `
        -WindowStyle Hidden `
        -Wait `
        -PassThru
    try {
        $exitCode = $process.ExitCode
    }
    finally {
        $process.Dispose()
    }
    if ($exitCode -ne 0) {
        throw "Command failed with exit code ${exitCode}: $commandText"
    }
    if (-not (Test-Path -LiteralPath $IconPath -PathType Leaf)) {
        throw "ModelGlot did not export its Windows app icon to '$IconPath'."
    }
}

function Initialize-OptimizerOwnershipRecord {
    param([Parameter(Mandatory = $true)][string] $ToolBin)

    $manager = $null
    foreach ($extension in @(".exe", ".cmd", ".bat", "")) {
        $candidate = Join-Path $ToolBin "modelglot-optimizers$extension"
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $manager = $candidate
            break
        }
    }
    if (-not $manager) {
        Write-Host "warning: The ModelGlot component manager is unavailable; the optimizer ownership record was not created."
        return
    }
    Write-UiCommand "+ $(Format-Command -FilePath $manager -Arguments @("init"))"
    if ($DryRun) {
        return
    }
    $originalErrorPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $global:LASTEXITCODE = 0
        & $manager init 2>&1 | Out-Null
        $exitCode = $LASTEXITCODE
    }
    catch {
        Write-Host "warning: Could not create the ModelGlot optimizer ownership record ($($_.Exception.Message)). The installation continues."
        return
    }
    finally {
        $ErrorActionPreference = $originalErrorPreference
    }
    if ($exitCode -ne 0) {
        Write-Host "warning: Could not create the ModelGlot optimizer ownership record (exit code $exitCode). The installation continues."
    }
}

function Configure-AndConfirmModelGlot {
    Start-InstallStep "PATH configuration"
    $iconPath = Join-Path $env:USERPROFILE ".modelglot\app-icon.ico"
    if ($DryRun) {
        Write-UiCommand "+ uv tool update-shell"
        Write-UiCommand "+ uv tool dir --bin"
        Write-UiCommand "+ verify modelglot-desktop, modelglot-server, modelglot-claude, modelglot-codex, modelglot-pi, modelglot-opencode, modelglot-cline, modelglot-hermes, modelglot-dsh, modelglot-grok, modelglot-muse, modelglot-aider, and modelglot-agy in the uv tool bin directory"
        Write-UiCommand "+ modelglot-server --version"
        Export-ModelGlotDesktopIcon `
            -DesktopCommand "<uv-tool-bin>\modelglot-desktop.exe" `
            -IconPath $iconPath
        Install-ModelGlotDesktopShortcuts `
            -DesktopCommand "<uv-tool-bin>\modelglot-desktop.exe" `
            -IconPath $iconPath
        return
    }

    $uvCommand = Get-ApplicationCommand "uv"
    if (-not $uvCommand) {
        throw "uv is not available for PATH configuration."
    }
    Invoke-NativeCommand -FilePath $uvCommand.Source -Arguments @("tool", "update-shell")
    $toolBin = Add-UvToolBinDirectory -UvPath $uvCommand.Source
    Start-InstallStep "ModelGlot verification"
    $toolBinPath = ([IO.Path]::GetFullPath($toolBin)).TrimEnd(
        [IO.Path]::DirectorySeparatorChar,
        [IO.Path]::AltDirectorySeparatorChar
    )
    $installedCommands = @{}
    foreach ($commandName in @("modelglot-desktop", "modelglot-server", "modelglot-claude", "modelglot-codex", "modelglot-pi", "modelglot-opencode", "modelglot-cline", "modelglot-hermes", "modelglot-dsh", "modelglot-grok", "modelglot-muse", "modelglot-aider", "modelglot-agy", "modelglot-doctor", "modelglot-update.cmd")) {
        $command = Get-ApplicationCommand $commandName
        if (-not $command) {
            throw "ModelGlot installation did not create '$commandName'."
        }
        $commandDirectory = ([IO.Path]::GetFullPath((Split-Path -Parent $command.Source))).TrimEnd(
            [IO.Path]::DirectorySeparatorChar,
            [IO.Path]::AltDirectorySeparatorChar
        )
        if (-not $commandDirectory.Equals($toolBinPath, [StringComparison]::OrdinalIgnoreCase)) {
            throw "'$commandName' resolved outside the uv tool bin directory: $($command.Source)"
        }
        $installedCommands[$commandName] = $command.Source
    }

    Write-Host (Invoke-Utf8NativeCapture -FilePath $installedCommands["modelglot-server"] -Arguments @("--version"))
    Initialize-OptimizerOwnershipRecord -ToolBin $toolBinPath
    $script:ModelGlotVerified = $true
    Start-InstallStep "Desktop integration"
    Export-ModelGlotDesktopIcon `
        -DesktopCommand $installedCommands["modelglot-desktop"] `
        -IconPath $iconPath
    Install-ModelGlotDesktopShortcuts `
        -DesktopCommand $installedCommands["modelglot-desktop"] `
        -IconPath $iconPath
}

function Test-EquivalentPath {
    param(
        [string] $Left,
        [string] $Right
    )

    if ([string]::IsNullOrWhiteSpace($Left) -or [string]::IsNullOrWhiteSpace($Right)) {
        return $false
    }
    try {
        return [string]::Equals(
            [IO.Path]::GetFullPath($Left),
            [IO.Path]::GetFullPath($Right),
            [StringComparison]::OrdinalIgnoreCase
        )
    }
    catch {
        return $false
    }
}

function Set-ShortcutAppUserModelId {
    param(
        [string] $ShortcutPath,
        [string] $AppUserModelId
    )

    if (-not ("ModelGlotShortcutAppUserModelId" -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class ModelGlotShortcutAppUserModelId
{
    private const uint CLSCTX_INPROC_SERVER = 1;
    private const ushort VT_LPWSTR = 31;

    private static readonly Guid ClsidShellLink = new Guid("00021401-0000-0000-C000-000000000046");
    private static readonly Guid IidShellLinkW = new Guid("000214F9-0000-0000-C000-000000000046");
    private static readonly Guid IidPersistFile = new Guid("0000010B-0000-0000-C000-000000000046");
    private static readonly Guid IidPropertyStore = new Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99");
    private static readonly Guid PkeyAppUserModelIdFormat = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
    private const uint PkeyAppUserModelIdProperty = 5;

    [DllImport("ole32.dll")]
    private static extern int CoCreateInstance(
        ref Guid classId,
        IntPtr outer,
        uint context,
        ref Guid interfaceId,
        out IntPtr instance);

    [ComImport]
    [Guid("000214F9-0000-0000-C000-000000000046")]
    [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IShellLinkW
    {
        [PreserveSig]
        int QueryInterface(ref Guid interfaceId, out IntPtr instance);

        [PreserveSig]
        uint AddRef();

        [PreserveSig]
        uint Release();
    }

    [ComImport]
    [Guid("0000010B-0000-0000-C000-000000000046")]
    [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPersistFile
    {
        [PreserveSig]
        int GetClassID(out Guid classId);

        [PreserveSig]
        int IsDirty();

        [PreserveSig]
        int Load([MarshalAs(UnmanagedType.LPWStr)] string fileName, uint mode);

        [PreserveSig]
        int Save([MarshalAs(UnmanagedType.LPWStr)] string fileName, [MarshalAs(UnmanagedType.Bool)] bool remember);

        [PreserveSig]
        int SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string fileName);

        [PreserveSig]
        int GetCurFile(IntPtr fileName, uint fileNameLength, out uint flags);
    }

    [ComImport]
    [Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPropertyStore
    {
        [PreserveSig]
        int GetCount(out uint count);

        [PreserveSig]
        int GetAt(uint index, out PropertyKey key);

        [PreserveSig]
        int GetValue(ref PropertyKey key, out PropVariant value);

        [PreserveSig]
        int SetValue(ref PropertyKey key, ref PropVariant value);

        [PreserveSig]
        int Commit();
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    private struct PropertyKey
    {
        public Guid FormatId;
        public uint PropertyId;
    }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    private struct PropVariant
    {
        [FieldOffset(0)]
        public ushort ValueType;

        [FieldOffset(8)]
        public IntPtr Value;
    }

    public static void SetAppUserModelId(string shortcutPath, string appUserModelId)
    {
        if (String.IsNullOrWhiteSpace(shortcutPath))
        {
            throw new ArgumentException("A shortcut path is required.", "shortcutPath");
        }
        if (String.IsNullOrWhiteSpace(appUserModelId))
        {
            throw new ArgumentException("An AppUserModelID is required.", "appUserModelId");
        }

        IntPtr shellLinkPointer = IntPtr.Zero;
        try
        {
            Guid classId = ClsidShellLink;
            Guid interfaceId = IidShellLinkW;
            Check(
                CoCreateInstance(ref classId, IntPtr.Zero, CLSCTX_INPROC_SERVER, ref interfaceId, out shellLinkPointer),
                "Could not create the Windows shell link");
            IShellLinkW shellLink = (IShellLinkW)Marshal.GetObjectForIUnknown(shellLinkPointer);
            IPersistFile persistFile = QueryInterface<IPersistFile>(shellLink, IidPersistFile);
            Check(persistFile.Load(shortcutPath, 0x42), "Could not load the shortcut '" + shortcutPath + "'");

            IPropertyStore propertyStore = QueryInterface<IPropertyStore>(shellLink, IidPropertyStore);
            PropertyKey key = new PropertyKey
            {
                FormatId = PkeyAppUserModelIdFormat,
                PropertyId = PkeyAppUserModelIdProperty
            };
            PropVariant value = new PropVariant();
            value.ValueType = VT_LPWSTR;
            value.Value = Marshal.StringToCoTaskMemUni(appUserModelId);
            try
            {
                Check(propertyStore.SetValue(ref key, ref value), "Could not set System.AppUserModel.ID on the shortcut '" + shortcutPath + "'");
                Check(propertyStore.Commit(), "Could not commit System.AppUserModel.ID on the shortcut '" + shortcutPath + "'");
            }
            finally
            {
                Marshal.FreeCoTaskMem(value.Value);
            }

            Check(persistFile.Save(shortcutPath, true), "Could not save the shortcut '" + shortcutPath + "'");
            Check(persistFile.SaveCompleted(shortcutPath), "Could not finish saving the shortcut '" + shortcutPath + "'");
        }
        finally
        {
            if (shellLinkPointer != IntPtr.Zero)
            {
                Marshal.Release(shellLinkPointer);
            }
        }
    }

    private static T QueryInterface<T>(IShellLinkW shellLink, Guid interfaceId)
    {
        IntPtr unknown = Marshal.GetIUnknownForObject(shellLink);
        IntPtr instance = IntPtr.Zero;
        try
        {
            Check(Marshal.QueryInterface(unknown, ref interfaceId, out instance), "The Windows shell link does not support " + interfaceId.ToString());
            return (T)Marshal.GetObjectForIUnknown(instance);
        }
        finally
        {
            if (instance != IntPtr.Zero)
            {
                Marshal.Release(instance);
            }
            Marshal.Release(unknown);
        }
    }

    private static void Check(int result, string message)
    {
        if (result < 0)
        {
            throw new COMException(message + " (HRESULT 0x" + result.ToString("X8") + ").", result);
        }
    }
}
'@
    }

    [ModelGlotShortcutAppUserModelId]::SetAppUserModelId($ShortcutPath, $AppUserModelId)
}

function Install-ModelGlotDesktopShortcuts {
    param(
        [string] $DesktopCommand,
        [string] $IconPath
    )

    $desktopShortcutPath = Join-Path $env:USERPROFILE "Desktop\ModelGlot.lnk"
    $startMenuShortcutPath = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\ModelGlot.lnk"
    $shortcutPaths = @($desktopShortcutPath, $startMenuShortcutPath)
    foreach ($shortcutPath in $shortcutPaths) {
        Write-UiCommand "+ create shortcut $(Format-Argument $shortcutPath) -> $(Format-Argument $DesktopCommand)"
        Write-UiCommand "+ set System.AppUserModel.ID $(Format-Argument $ModelGlotAppUserModelId) on $(Format-Argument $shortcutPath)"
    }
    if ($DryRun) {
        return
    }

    $shell = New-Object -ComObject WScript.Shell
    foreach ($shortcutPath in $shortcutPaths) {
        if (Test-Path -LiteralPath $shortcutPath) {
            try {
                $existingShortcut = $shell.CreateShortcut($shortcutPath)
                $isModelGlotShortcut = Test-EquivalentPath -Left $existingShortcut.TargetPath -Right $DesktopCommand
            }
            catch {
                $isModelGlotShortcut = $false
            }
            if (-not $isModelGlotShortcut) {
                Write-Host "A shortcut not managed by ModelGlot already exists at $shortcutPath; leaving it unchanged."
                continue
            }
        }
        $parent = Split-Path -Parent $shortcutPath
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
        $shortcut = $shell.CreateShortcut($shortcutPath)
        $shortcut.TargetPath = $DesktopCommand
        $shortcut.WorkingDirectory = $env:USERPROFILE
        $shortcut.IconLocation = "$IconPath,0"
        $shortcut.Description = "Run ModelGlot in the background"
        $shortcut.Save()
        try {
            Set-ShortcutAppUserModelId `
                -ShortcutPath $shortcutPath `
                -AppUserModelId $ModelGlotAppUserModelId
        }
        catch {
            if ($shortcutPath -eq $startMenuShortcutPath) {
                throw "Failed to set System.AppUserModel.ID on the Start Menu shortcut '$shortcutPath'. $($_.Exception.Message)"
            }
            Write-Warning "Could not set System.AppUserModel.ID on the Desktop shortcut '$shortcutPath'. Installation will continue. $($_.Exception.Message)"
        }
        if ($shortcutPath -eq $desktopShortcutPath) { $script:DesktopReady = $true }
    }
}

function Show-InstallerNextSteps {
    Write-Host "`nModelGlot is installed and verified."
    if ($script:DesktopReady) {
        Write-Host "Open the ModelGlot desktop shortcut to run it in the background."
    }
    Write-Host "For terminal use, start the proxy with: modelglot-server"
    if ($script:InstallClaudeCode) {
        Write-Host "Run Claude Code CLI with: modelglot-claude"
    }
    if ($script:InstallCodex) {
        Write-Host "Run Codex CLI with: modelglot-codex"
    }
    if ($script:PiAvailable) {
        Write-Host "Run Pi CLI with: modelglot-pi"
    }
    if ($script:InstallOpenCode) {
        Write-Host "Run OpenCode CLI with: modelglot-opencode"
    }
    if ($script:InstallCline) {
        Write-Host "Run Cline CLI with: modelglot-cline"
    }
    if ($script:InstallHermes) {
        Write-Host "Run Hermes Agent CLI with: modelglot-hermes"
    }
    if ($script:InstallDsh) {
        Write-Host "Run DeepSeek Harness CLI with: modelglot-dsh"
    }
    if ($script:InstallGrok) {
        Write-Host "Run Grok Build TUI with: modelglot-grok"
    }
    if ($script:MuseAvailable) {
        Write-Host "Run Muse Code CLI with: modelglot-muse"
    }
    if ($script:InstallAider) {
        Write-Host "Run Aider with: modelglot-aider"
    }
    if ($script:InstallAgy) {
        Write-Host "Run Antigravity CLI with: modelglot-agy"
    }

}

function Get-InstalledModelGlotVersion {
    # Look where uv usually lives without changing the PATH the installer preserves.
    $originalPath = $env:Path
    $originalErrorPreference = $ErrorActionPreference
    try {
        Add-KnownBinDirectories
        $uv = Get-ApplicationCommand "uv"
        if (-not $uv) { return $null }
        $ErrorActionPreference = "Continue"
        $global:LASTEXITCODE = $null
        $listing = @(& $uv.Source tool list 2>$null)
        if ($LASTEXITCODE -ne 0) { return $null }
        foreach ($line in $listing) {
            if ("$line" -cmatch '\Amodelglot v(\S+)') { return $Matches[1] }
        }
        return $null
    }
    catch { return $null }
    finally {
        $ErrorActionPreference = $originalErrorPreference
        $env:Path = $originalPath
    }
}

function Compare-ModelGlotVersions {
    # Returns older, current, or newer for an installed version against a release.
    param([string] $Installed, [string] $Release)

    $pattern = '\A(\d+)\.(\d+)\.(\d+)(.*)\z'
    if ($Release -cnotmatch $pattern -or $Matches[4]) { return $null }
    $releaseParts = @([Numerics.BigInteger]::Parse($Matches[1]), [Numerics.BigInteger]::Parse($Matches[2]), [Numerics.BigInteger]::Parse($Matches[3]))
    if ($Installed -cnotmatch $pattern) { return $null }
    $installedParts = @([Numerics.BigInteger]::Parse($Matches[1]), [Numerics.BigInteger]::Parse($Matches[2]), [Numerics.BigInteger]::Parse($Matches[3]))
    $suffix = $Matches[4]
    for ($i = 0; $i -lt 3; $i++) {
        if ($installedParts[$i] -gt $releaseParts[$i]) { return "newer" }
        if ($installedParts[$i] -lt $releaseParts[$i]) { return "older" }
    }
    # Local and post builds follow the release; dev and pre-releases precede it.
    if (-not $suffix) { return "current" }
    if ($suffix -cmatch '\A(\+|\.post)') { return "newer" }
    return "older"
}

function Test-ModelGlotUpdateNeeded {
    if ($ModelGlotInstallRef) {
        Write-Host "Refreshing ModelGlot from $ModelGlotInstallRef."
        return $true
    }
    $installed = Get-InstalledModelGlotVersion
    if (-not $installed) { return $true }
    $comparison = Compare-ModelGlotVersions -Installed $installed -Release $ModelGlotInstallVersion
    if ($comparison -eq "current") {
        Write-Host "ModelGlot $installed is already up to date."
        return $false
    }
    if ($comparison -eq "newer") {
        Write-Host "ModelGlot $installed is newer than the published version $ModelGlotInstallVersion. No update needed."
        return $false
    }
    if ($comparison -eq "older") {
        Write-Host "ModelGlot update available: $installed -> $ModelGlotInstallVersion."
    }
    return $true
}

function Invoke-SelectedReleaseInstaller {
    param([hashtable] $InstallerArguments)

    try {
        if (-not $ModelGlotInstallVersion) {
            $releaseBase = "$ModelGlotRepository/releases"
            $response = Invoke-WebRequest -Uri "$releaseBase/latest" -UseBasicParsing -TimeoutSec 10 -MaximumRedirection 5
            $selectedUrl = if ($response.BaseResponse.PSObject.Properties['ResponseUri']) {
                $response.BaseResponse.ResponseUri.AbsoluteUri
            } else { $response.BaseResponse.RequestMessage.RequestUri.AbsoluteUri }
            $prefix = "$releaseBase/tag/v"
            if (-not $selectedUrl.StartsWith($prefix, [StringComparison]::Ordinal)) { throw "GitHub returned an unexpected ModelGlot release URL." }
            $ModelGlotInstallVersion = $selectedUrl.Substring($prefix.Length)
            if ($ModelGlotInstallVersion -cnotmatch $ModelGlotReleasePattern) { throw "GitHub did not return a canonical ModelGlot release version." }
            if ((Compare-ModelGlotVersions -Installed $ModelGlotInstallVersion -Release $ModelGlotMinimumReleaseVersion) -eq "older") {
                throw "GitHub's latest release is legacy v$ModelGlotInstallVersion. No ModelGlot release is available yet; install from -Ref main."
            }
        }
        $text = Invoke-RestMethod -Uri "$ModelGlotRawBase/v$ModelGlotInstallVersion/scripts/install.ps1" -TimeoutSec 10 -MaximumRedirection 5
        if ($text -isnot [string] -or [string]::IsNullOrWhiteSpace($text)) { throw "The installer for ModelGlot $ModelGlotInstallVersion was empty or invalid." }
        $installer = [scriptblock]::Create($text)
    } catch {
        Write-Host "Retry: $(Get-InstallerRetryCommand)"
        throw
    }
    $previousContext = @{}
    foreach ($name in @('MODELGLOT_INSTALL_VERSION', '_MODELGLOT_INSTALLER_RELEASE')) {
        $previousContext[$name] = Get-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
    }
    try {
        $env:MODELGLOT_INSTALL_VERSION = $ModelGlotInstallVersion
        $env:_MODELGLOT_INSTALLER_RELEASE = $ModelGlotInstallVersion
        & $installer @InstallerArguments
    } finally {
        foreach ($name in $previousContext.Keys) {
            if ($null -ne $previousContext[$name]) { Set-Item -LiteralPath "Env:$name" -Value $previousContext[$name].Value }
            else { Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue }
        }
    }
}

function Read-ToolchainRequirements {
    param([string] $Text)

    $section = ""
    $sections = @{}
    $values = @{}
    $number = '(0|[1-9][0-9]*)'
    $version = "$number\.$number\.$number"
    foreach ($rawLine in ($Text -split "`n")) {
        $line = $rawLine.Trim()
        if ($line.StartsWith('[')) {
            $section = ""
            if ($line -cmatch '^\[project\]\s*(#.*)?$') { $section = "project" }
            if ($line -cmatch '^\[tool\.uv\]\s*(#.*)?$') { $section = "uv" }
            if ($section) {
                if ($sections.ContainsKey($section)) { throw "Duplicate toolchain table." }
                $sections[$section] = $true
            }
            continue
        }
        if (($section -eq "project" -and $line -cmatch '^requires-python\s*=') -or
            ($section -eq "uv" -and $line -cmatch '^required-version\s*=')) {
            if ($values.ContainsKey($section)) { throw "Duplicate toolchain requirement." }
            $value = ($line -split '=', 2)[1].TrimStart()
            $operator = if ($section -eq "project") { "==" } else { ">=" }
            if ($value -cnotmatch ('^(?<quote>["''])' + $operator + '(?<version>' + $version + ')\k<quote>\s*(#.*)?$')) {
                throw "Invalid $section toolchain requirement."
            }
            $values[$section] = $Matches.version
        }
    }
    if (-not $values.ContainsKey("project") -or -not $values.ContainsKey("uv")) {
        throw "Missing Python or uv requirement in pyproject.toml."
    }
    return @{ Python = $values.project; Uv = $values.uv }
}

function Get-ReleaseToolchain {
    $metadataRef = if ($ModelGlotInstallRef) { $ModelGlotInstallRef } else { "v$ModelGlotInstallVersion" }
    $metadataUrl = "$ModelGlotRawBase/$metadataRef/pyproject.toml"
    $text = Invoke-RestMethod -Uri $metadataUrl -TimeoutSec 10 -MaximumRedirection 5 -ErrorAction Stop
    if ($text -isnot [string]) { throw "Invalid pyproject.toml response for ModelGlot $metadataRef." }
    return Read-ToolchainRequirements -Text $text
}

if ($Help) {
    Show-Usage
    return
}

if ($RemainingArgs.Count -gt 0) {
    Show-Usage
    throw "Unknown option: $($RemainingArgs -join ' ')"
}

if ($ModelGlotInstallRef) {
    if ($ModelGlotInstallRef -cnotmatch '\A[A-Za-z0-9._/-]+\z' -or $ModelGlotInstallRef.Contains("..") -or $ModelGlotInstallRef.Contains("//") -or $ModelGlotInstallRef.StartsWith("/") -or $ModelGlotInstallRef.EndsWith("/") -or $ModelGlotInstallRef.Contains("@{")) {
        throw "-Ref must be a valid Git branch or tag name."
    }
    if ($ModelGlotInstallVersion) { throw "-Ref and MODELGLOT_INSTALL_VERSION cannot be used together." }
}

if ($ModelGlotInstallVersion -and $ModelGlotInstallVersion -cnotmatch $ModelGlotReleasePattern) {
    throw "MODELGLOT_INSTALL_VERSION must be a canonical major.minor.patch release."
}

if ((-not [string]::IsNullOrWhiteSpace($TorchBackend)) -and (-not $VoiceLocal)) {
    throw "-TorchBackend requires -VoiceLocal."
}

$script:CoreOnly = ([Environment]::GetEnvironmentVariable("MODELGLOT_INSTALLER_CORE_ONLY") -eq "1")
if ($script:CoreOnly -and ($script:EnableRtkHeadroom -or $script:EnableCuaDriver -or $VoiceLocal -or $TorchBackend)) {
    throw "Core-only updates cannot install optional components. Run the installer without -Update to change components."
}

if (-not $DryRun) {
    # A public pin requests a release; only the consumed marker skips dispatch.
    $installerRelease = [Environment]::GetEnvironmentVariable("_MODELGLOT_INSTALLER_RELEASE")
    if ($installerRelease -and $installerRelease -cne $ModelGlotInstallVersion) { throw "Invalid ModelGlot release handoff." }
    Remove-Item Env:_MODELGLOT_INSTALLER_RELEASE -ErrorAction SilentlyContinue
    if (-not $installerRelease -and -not $ModelGlotInstallRef) {
        $installerParameters = @{} + $PSBoundParameters
        Invoke-SelectedReleaseInstaller -InstallerArguments $installerParameters
        return
    }
    if ($Update -and -not (Test-ModelGlotUpdateNeeded)) {
        return
    }
    try {
        $requirements = Get-ReleaseToolchain
    } catch {
        if ($ModelGlotInstallVersion) {
            Write-Host "Could not load toolchain requirements for ModelGlot $ModelGlotInstallVersion."
            Write-Host "Retry: $(Get-InstallerRetryCommand)"
        }
        throw
    }
    # Windows on ARM emulates x64 for broader Python wheel support.
    $PythonRequest = "cpython-$($requirements.Python)-windows-x86_64-none"
    $MinUvVersion = $requirements.Uv
}
Initialize-InstallLog
Write-UiBanner
$script:InstallSteps["Preflight"] = "Not attempted"
$installSucceeded = $false
$installError = $null
try {
    Start-InstallStep "Preflight"
    # Preserve the user's winning command before adding installer search paths.
    $script:OriginalOpenCode = Get-ApplicationCommand "opencode"
    $script:OriginalOpenCodeSearchPath = $env:Path
    Add-KnownBinDirectories
    $script:InstallCline = [bool] ((Get-ApplicationCommand "cline") -or (Get-ApplicationCommand "npm"))
    Write-Step "Checking for running ModelGlot processes"
    Assert-NoModelGlotProcessesRunning

    if (-not (Test-InteractiveInstaller)) {
        $hasDsh = [bool] (Get-ApplicationCommand "dsh")
        $hasDryRunToolchain = [bool] (
            $DryRun -and
            (Get-ApplicationCommand "node") -and
            (Get-ApplicationCommand "npm")
        )
        $script:InstallDsh = $hasDsh -or $hasDryRunToolchain -or (Test-DshToolchain)
    }

    if (Test-InteractiveInstaller -and -not $script:CoreOnly) {
        Write-Step "Choosing coding agents"
        Select-CodingAgents
    }

    $script:InstallSteps["uv"] = "Not attempted"
    $selectedAgents = @()
    if (-not $script:CoreOnly) {
        foreach ($choice in @(
            @("Claude Code CLI", $script:InstallClaudeCode), @("Codex CLI", $script:InstallCodex),
            @("Pi CLI", $script:InstallPi), @("OpenCode CLI", $script:InstallOpenCode),
            @("Cline CLI", $script:InstallCline), @("Hermes Agent CLI", $script:InstallHermes),
            @("DeepSeek Harness CLI", $script:InstallDsh), @("Grok Build TUI", $script:InstallGrok),
            @("Muse Code CLI", $script:InstallMuse), @("Aider", $script:InstallAider),
            @("Antigravity CLI", $script:InstallAgy)
        )) {
            if ($choice[1]) {
                $script:InstallSteps[$choice[0]] = "Not attempted"
                $selectedAgents += $choice[0]
            }
        }
        foreach ($name in @("ModelGlot package", "PATH configuration", "ModelGlot verification", "Desktop integration")) {
            $script:InstallSteps[$name] = "Not attempted"
        }
        if ($script:EnableCuaDriver) {
            $script:InstallSteps["Cua Driver"] = "Not attempted"
        }
        if ($script:EnableRtkHeadroom) {
            $script:InstallSteps["Headroom verification"] = "Not attempted"
            $script:InstallSteps["RTK configuration"] = "Not attempted"
            $script:InstallSteps["Headroom configuration"] = "Not attempted"
        }
    }
    else {
        foreach ($name in @("ModelGlot package", "PATH configuration", "ModelGlot verification")) {
            $script:InstallSteps[$name] = "Not attempted"
        }
        if ($script:DesktopReady) {
            $script:InstallSteps["Desktop integration"] = "Not attempted"
        }
    }

    Write-Host ""
    Write-UiText -Text "Installation plan:" -Tone "accent"
    if ($script:CoreOnly) {
        Write-UiText -Text "  Install or update ModelGlot (core only)." -Tone "dim"
    }
    else {
        Write-UiText -Text "  Install or update ModelGlot." -Tone "dim"
        if ($selectedAgents.Count -gt 0) {
            Write-UiText -Text "  Verify or install: $($selectedAgents -join ', ')." -Tone "dim"
        }
        else {
            Write-UiText -Text "  Nessun coding agent: installerai solo ModelGlot." -Tone "dim"
        }
    }
    if ($VoiceLocal) { Write-UiText -Text "  Include local voice support." -Tone "dim" }
    if ($TorchBackend) { Write-UiText -Text "  PyTorch backend: $TorchBackend" -Tone "dim" }
    if ($script:EnableRtkHeadroom) { Write-UiText -Text "  Run RTK + Headroom setup for supported selected agents." -Tone "dim" }
    if ($script:EnableCuaDriver) { Write-UiText -Text "  Install the recommended Cua Driver computer use component." -Tone "dim" }
    Write-UiText -Text "Press Ctrl+C to cancel. You can rerun the installer afterward." -Tone "dim"
    $script:InstallStageCount = $script:InstallSteps.Count - 1

    if (-not $script:CoreOnly) {
        Confirm-SelectedPrerequisites
    }

    Start-InstallStep "uv" "Ensuring uv $MinUvVersion or newer is installed"
    Ensure-Uv

    if (-not $script:CoreOnly) {
        Ensure-SelectedCodingAgents
    }

    Start-InstallStep "ModelGlot package" "Installing or updating ModelGlot"
    Install-ModelGlot

    Configure-AndConfirmModelGlot

    if ($script:EnableCuaDriver) {
        Start-InstallStep "Cua Driver" "Installing or verifying Cua Driver"
        Ensure-CuaDriver
        Register-CuaRecord
    }
    if ($script:EnableRtkHeadroom) {
        Start-InstallStep "Headroom verification"
        Ensure-Headroom
        Register-HeadroomRecord
        Start-InstallStep "RTK configuration"
        Configure-RtkForSelectedAgents
        Register-RtkRecord
        Start-InstallStep "Headroom configuration"
        Configure-HeadroomForSelectedAgents
    }
    Complete-InstallStep
    $installSucceeded = $true
}
catch {
    $installError = $_
    Write-InstallLog $_.Exception.Message
    throw
}
finally {
    $cancelled = (-not $installSucceeded) -and ($null -eq $installError)
    if ($cancelled) { Complete-InstallStep "Cancelled" }
    elseif (-not $installSucceeded) { Complete-InstallStep "Failed" }
    Show-InstallReport -Succeeded $installSucceeded -Cancelled $cancelled
    if ($script:ModelGlotVerified) { Show-InstallerNextSteps }
}

if ($DryRun) {
    Write-Host ""
    Write-UiText -Text "Dry run complete. No changes were made." -Tone "warn"
}
