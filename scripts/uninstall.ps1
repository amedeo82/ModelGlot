param(
    [switch] $DryRun,
    [switch] $KeepIntegrations,
    [switch] $KeepOptimizers,
    [switch] $KeepComponents,
    [switch] $Help,
    [Parameter(ValueFromRemainingArguments = $true)]
    [object[]] $RemainingArgs = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$PackageName = "modelglot"
$ModelGlotHomeDirname = ".modelglot"
$script:UiBlock = [string][char]0x2588
$script:UiGlyph = [string][char]0x29BF
$script:UiEmDash = [string][char]0x2014
$script:UiMiddleDot = [string][char]0x00B7
$script:UiCheck = [string][char]0x2713
$script:UiHeavyCheck = [string][char]0x2714
$script:UiRule = ([string][char]0x2500) * 54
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
$script:UvPath = ""
$script:UvToolBin = ""

function Show-Usage {
    @"
Usage: uninstall.ps1 [options]

Removes the ModelGlot uv tools, then deletes ~/.modelglot/ after removal is verified.
Removes the coding agents, npm globals, the aider uv tool, uv and the PATH entries ModelGlot added.
Keeps user data, pre-existing installations and shared PATH directories (~\.local\bin, the npm prefix).
Removes RTK, Headroom and Cua Driver only when ModelGlot installed them; external installations are preserved.

Options:
  -DryRun                Print commands without running them.
  -KeepComponents        Keep the components ModelGlot installed.
  -KeepIntegrations      Leave editor/app integrations unchanged.
  -KeepOptimizers        Keep ModelGlot-managed RTK, Headroom and Cua Driver installed.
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
    Write-Host $Text -ForegroundColor $script:UiToneConsole[$Tone]
}

function Write-UiCommand {
    param([Parameter(Mandatory = $true)][string] $Text)

    Write-UiText -Text $Text -Tone "dim"
}

function Write-UiHeader {
    Write-UiText -Text "$($script:UiGlyph) MODELGLOT $($script:UiEmDash) UNINSTALL" -Tone "fail"
    Write-UiText -Text $script:UiRule -Tone "dim"
    Write-Host ""
    if ($DryRun) {
        Write-UiText -Text "Dry run: nothing will be removed from this computer." -Tone "warn"
        Write-Host ""
    }
}

function Write-UiImpactPanel {
    Write-UiText -Text "  will be removed" -Tone "fail"
    Write-UiText -Text "  $($script:UiMiddleDot) uv tools: modelglot-desktop, modelglot-server, modelglot-claude ... modelglot-agy (17 commands)" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) the coding agents, npm globals and the aider uv tool ModelGlot installed" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) uv, when ModelGlot installed it" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) the PATH entries ModelGlot added" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) ModelGlot-managed RTK, Headroom and Cua Driver components" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) $env:USERPROFILE\$ModelGlotHomeDirname\  (logs, cache, local SQLite state)" -Tone "dim"
    Write-Host ""
    Write-UiText -Text "  will be kept" -Tone "ok"
    Write-UiText -Text "  $($script:UiMiddleDot) your data: agent sessions, credentials and project state" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) pre-existing installations ModelGlot found and reused" -Tone "dim"
    Write-UiText -Text "  $($script:UiMiddleDot) shared PATH directories: $env:USERPROFILE\.local\bin and the npm prefix" -Tone "dim"
    Write-Host ""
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

function Get-ApplicationCommand {
    param([string] $Name)

    $commands = @(Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue)
    if ($commands.Count -eq 0) {
        return $null
    }
    return $commands[0]
}

function Invoke-NativeResult {
    param(
        [string] $FilePath,
        [string[]] $Arguments
    )

    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $global:LASTEXITCODE = 0
        $output = (& $FilePath @Arguments 2>&1 | Out-String).Trim()
        return [pscustomobject] @{
            ExitCode = $LASTEXITCODE
            Output = $output
        }
    }
    finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
}

function Test-MissingUvToolError {
    param(
        [string] $Output,
        [string] $PackageName
    )

    $normalized = $Output.ToLowerInvariant()
    return $normalized.Contains($PackageName) -and $normalized.Contains("is not installed")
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

function Add-KnownUvPaths {
    Add-PathEntry (Join-Path $env:USERPROFILE ".local\bin")
    Add-PathEntry (Join-Path $env:USERPROFILE ".cargo\bin")
}

function Assert-NoModelGlotProcessesRunning {
    $running = @()
    foreach ($commandName in $ModelGlotCommands) {
        $processes = @(Get-Process -Name $commandName -ErrorAction SilentlyContinue)
        if ($processes.Count -gt 0) {
            $running += $commandName
        }
    }
    if ($running.Count -gt 0) {
        throw "ModelGlot is still running ($($running -join ', ')). Stop those processes, then rerun uninstall."
    }
}

function Initialize-UvContext {
    Add-KnownUvPaths

    if ($DryRun) {
        Write-UiCommand "+ uv tool dir --bin"
        return
    }

    $uvCommand = Get-ApplicationCommand "uv"
    if (-not $uvCommand) {
        throw "uv is required to remove the ModelGlot tool. Install uv, then rerun this uninstaller; ~/.modelglot was not deleted."
    }
    $script:UvPath = $uvCommand.Source

    $commandText = Format-Command -FilePath $script:UvPath -Arguments @("tool", "dir", "--bin")
    Write-UiCommand "+ $commandText"
    $result = Invoke-NativeResult -FilePath $script:UvPath -Arguments @("tool", "dir", "--bin")
    if ($result.ExitCode -ne 0) {
        if (-not [string]::IsNullOrWhiteSpace($result.Output)) {
            [Console]::Error.WriteLine($result.Output)
        }
        throw "Could not determine the uv tool bin directory (exit code $($result.ExitCode)); ~/.modelglot was not deleted."
    }
    $script:UvToolBin = $result.Output.Trim()
    if ([string]::IsNullOrWhiteSpace($script:UvToolBin)) {
        throw "uv returned an empty tool bin directory; ~/.modelglot was not deleted."
    }
}

function Uninstall-UvTool {
    param([string] $PackageName)

    Write-UiCommand "+ uv tool uninstall $PackageName"
    if ($DryRun) {
        return
    }

    $result = Invoke-NativeResult -FilePath $script:UvPath -Arguments @(
        "tool",
        "uninstall",
        $PackageName
    )
    if ($result.ExitCode -eq 0) {
        if (-not [string]::IsNullOrWhiteSpace($result.Output)) {
            Write-Host $result.Output
        }
        return
    }
    if (Test-MissingUvToolError -Output $result.Output -PackageName $PackageName) {
        Write-Host "$PackageName uv tool is already absent; continuing with entry point verification."
        return
    }
    if (-not [string]::IsNullOrWhiteSpace($result.Output)) {
        [Console]::Error.WriteLine($result.Output)
    }
    throw "uv tool uninstall $PackageName failed with exit code $($result.ExitCode); ~/.modelglot was not deleted."
}

function Uninstall-ModelGlot {
    Uninstall-UvTool -PackageName $PackageName
}

function Disconnect-ModelGlotIntegrations {
    if ($KeepIntegrations) {
        return
    }
    if ($DryRun) {
        Write-UiCommand "+ modelglot-doctor --disconnect-integrations"
        return
    }
    $doctorPath = $null
    foreach ($extension in @(".exe", ".cmd", ".bat", "")) {
        $candidate = Join-Path $script:UvToolBin "modelglot-doctor$extension"
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $doctorPath = $candidate
            break
        }
    }
    if (-not $doctorPath) {
        throw "ModelGlot's integration cleanup command is unavailable. Update ModelGlot first, or disconnect editor/app integrations manually and rerun with -KeepIntegrations. ModelGlot data was not deleted."
    }
    Write-UiCommand "+ $(Format-Command -FilePath $doctorPath -Arguments @('--disconnect-integrations'))"
    $result = Invoke-NativeResult -FilePath $doctorPath -Arguments @("--disconnect-integrations")
    if (-not [string]::IsNullOrWhiteSpace($result.Output)) {
        Write-Host $result.Output
    }
    if ($result.ExitCode -ne 0) {
        throw "Editor/app integration cleanup failed. Correct the reported problem and retry. For older ModelGlot versions, update first or disconnect manually and rerun with -KeepIntegrations. ModelGlot and its data were not deleted."
    }
}

function Confirm-ModelGlotCommandsRemoved {
    if ($DryRun) {
        Write-UiCommand "+ verify all ModelGlot entry points are absent from the uv tool bin directory"
        return
    }

    $remaining = @()
    $extensions = @("", ".exe", ".cmd", ".bat", ".ps1")
    foreach ($commandName in $ModelGlotCommands) {
        foreach ($extension in $extensions) {
            $commandPath = Join-Path $script:UvToolBin "$commandName$extension"
            if (Test-Path -LiteralPath $commandPath) {
                $remaining += $commandPath
            }
        }
    }
    if ($remaining.Count -gt 0) {
        throw "ModelGlot entry points remain after uv uninstall: $($remaining -join ', '); ~/.modelglot was not deleted."
    }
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

function Test-ModelGlotDesktopShortcutTarget {
    param([string] $TargetPath)

    foreach ($extension in @("", ".exe", ".cmd", ".bat", ".ps1")) {
        $expectedTarget = Join-Path $script:UvToolBin "modelglot-desktop$extension"
        if (Test-EquivalentPath -Left $TargetPath -Right $expectedTarget) {
            return $true
        }
    }
    return $false
}

function Remove-ModelGlotDesktopShortcuts {
    $shortcutPaths = @(
        (Join-Path $env:USERPROFILE "Desktop\ModelGlot.lnk"),
        (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\ModelGlot.lnk")
    )
    $shell = New-Object -ComObject WScript.Shell
    foreach ($shortcutPath in $shortcutPaths) {
        if (-not (Test-Path -LiteralPath $shortcutPath)) {
            continue
        }
        try {
            $shortcut = $shell.CreateShortcut($shortcutPath)
            $isModelGlotShortcut = Test-ModelGlotDesktopShortcutTarget -TargetPath $shortcut.TargetPath
        }
        catch {
            $isModelGlotShortcut = $false
        }
        if (-not $isModelGlotShortcut) {
            Write-Host "A shortcut not managed by ModelGlot exists at $shortcutPath; leaving it unchanged."
            continue
        }
        Write-UiCommand "+ Remove-Item -LiteralPath $(Format-Argument $shortcutPath) -Force"
        if (-not $DryRun) {
            Remove-Item -LiteralPath $shortcutPath -Force
        }
    }
}

function Remove-ModelGlotAppUserModelId {
    $registryPath = "Registry::HKEY_CURRENT_USER\Software\Classes\AppUserModelId\$ModelGlotAppUserModelId"
    if (-not (Test-Path -LiteralPath $registryPath)) {
        return
    }
    Write-UiCommand "+ Remove-Item -LiteralPath $(Format-Argument $registryPath) -Force"
    if (-not $DryRun) {
        Remove-Item -LiteralPath $registryPath -Force
    }
}

function Remove-ManagedComponents {
    if ($KeepOptimizers) {
        Write-Host "Keeping ModelGlot-managed RTK, Headroom and Cua Driver components."
        return
    }
    $manager = $null
    if (-not [string]::IsNullOrWhiteSpace($script:UvToolBin)) {
        $managerPath = Join-Path $script:UvToolBin "modelglot-optimizers"
        $manager = Get-Command $managerPath -CommandType Application -ErrorAction SilentlyContinue
    }
    if (-not $manager -and -not $DryRun) {
        Write-Host "No ModelGlot component manager found; skipping managed component removal."
        return
    }
    $managerSource = if ($manager) { $manager.Source } else { "<uv-tool-bin>\modelglot-optimizers" }
    Write-UiCommand "+ $(Format-Command -FilePath $managerSource -Arguments @("remove"))"
    if ($DryRun) {
        return
    }
    $componentError = $null
    try {
        & $managerSource remove
        if ($LASTEXITCODE -ne 0) {
            $componentError = "exit code $LASTEXITCODE"
        }
    }
    catch {
        $componentError = $_.Exception.Message
    }
    if ($componentError) {
        throw "Managed component removal failed ($componentError). ~/.modelglot was not deleted. Correct the reported problem and retry, or rerun with -KeepOptimizers to keep the components."
    }
}

function Remove-RecordedComponents {
    if ($KeepComponents) {
        Write-Host "Keeping the components ModelGlot installed."
        return
    }
    $cleanup = $null
    if (-not [string]::IsNullOrWhiteSpace($script:UvToolBin)) {
        foreach ($extension in @(".exe", ".cmd", ".bat", "")) {
            $candidate = Join-Path $script:UvToolBin "modelglot-cleanup$extension"
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $cleanup = $candidate
                break
            }
        }
    }
    if (-not $cleanup) {
        Write-Host "The ModelGlot cleanup command is unavailable; the recorded components could not be removed."
        return
    }
    Write-UiCommand "+ $(Format-Command -FilePath $cleanup -Arguments @("run", "--defer", "uv"))"
    if ($DryRun) {
        return
    }
    $cleanupError = $null
    $cleanupOutput = & $cleanup run --defer uv 2>&1
    $cleanupExitCode = $LASTEXITCODE
    if ($cleanupOutput) {
        $cleanupOutput | ForEach-Object { Write-Host $_ }
    }
    if ($cleanupExitCode -ne 0) {
        $cleanupError = "exit code $cleanupExitCode"
    }
    if ($cleanupError) {
        throw "Component cleanup failed ($cleanupError). ~/.modelglot was not deleted. Correct the reported problem and rerun the uninstaller."
    }
}

function Remove-TeardownPath {
    param([string] $Target)

    if (-not (Test-Path -LiteralPath $Target)) {
        return
    }
    $item = Get-Item -LiteralPath $Target -Force
    $isReparsePoint = ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0
    if ($isReparsePoint) {
        Write-UiCommand "+ cmd /c rmdir $(Format-Argument $Target)"
        cmd /d /c rmdir "$Target"
        return
    }
    Write-UiCommand "+ Remove-Item -LiteralPath $(Format-Argument $Target) -Recurse -Force"
    Remove-Item -LiteralPath $Target -Recurse -Force
}

function Remove-TeardownPathEntry {
    param([string] $Directory)

    $separator = [IO.Path]::PathSeparator
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not [string]::IsNullOrEmpty($userPath)) {
        $entries = @($userPath -split [regex]::Escape([string] $separator))
        $kept = @($entries | Where-Object {
            -not (Test-EquivalentPath -Left $_ -Right $Directory)
        })
        if ($kept.Count -ne $entries.Count) {
            Write-UiCommand "+ remove $(Format-Argument $Directory) from the user PATH"
            [Environment]::SetEnvironmentVariable("Path", ($kept -join $separator), "User")
        }
    }
    if (-not [string]::IsNullOrEmpty($env:Path)) {
        $processEntries = @($env:Path -split [regex]::Escape([string] $separator))
        $keptProcess = @($processEntries | Where-Object {
            -not (Test-EquivalentPath -Left $_ -Right $Directory)
        })
        if ($keptProcess.Count -ne $processEntries.Count) {
            $env:Path = $keptProcess -join $separator
        }
    }
}

function Apply-DeferredTeardown {
    $planPath = Join-Path (Join-Path $env:USERPROFILE $ModelGlotHomeDirname) "teardown.txt"
    if (-not (Test-Path -LiteralPath $planPath -PathType Leaf)) {
        Write-Host "No deferred teardown plan found; skipping deferred component removal."
        return
    }
    Write-Host "Applying the deferred teardown plan at $planPath."
    $lines = @(Get-Content -LiteralPath $planPath)
    foreach ($line in $lines) {
        if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith("#")) {
            continue
        }
        $parts = $line -split "`t", 2
        if ($parts.Count -ne 2) {
            continue
        }
        $kind = $parts[0].Trim()
        $target = $parts[1]
        if ([string]::IsNullOrWhiteSpace($target)) {
            continue
        }
        switch ($kind) {
            "delete-path" {
                if ($DryRun) {
                    Write-UiCommand "+ remove $(Format-Argument $target)"
                    continue
                }
                Remove-TeardownPath -Target $target
            }
            "path-entry" {
                if ($DryRun) {
                    Write-UiCommand "+ remove the PATH entry $(Format-Argument $target)"
                    continue
                }
                Remove-TeardownPathEntry -Directory $target
            }
            "npm-global" {
                $npm = Get-ApplicationCommand "npm"
                if (-not $npm) {
                    Write-Host "npm is not available; the global package $target was not removed."
                    continue
                }
                Write-UiCommand "+ npm uninstall -g $(Format-Argument $target)"
                if ($DryRun) {
                    continue
                }
                & $npm.Source uninstall -g $target 2>&1 | Out-Null
            }
            "uv-tool" {
                $uv = Get-ApplicationCommand "uv"
                if (-not $uv) {
                    Write-Host "Skipping the uv tool $target; uv is not available."
                    continue
                }
                Write-UiCommand "+ uv tool uninstall $(Format-Argument $target)"
                if ($DryRun) {
                    continue
                }
                & $uv.Source tool uninstall $target 2>&1 | Out-Null
            }
            default {
                Write-Host "Unknown deferred teardown step `"$kind`"; skipping $target."
            }
        }
    }
}

function Purge-ModelGlotHome {
    $modelglotHome = Join-Path $env:USERPROFILE $ModelGlotHomeDirname
    if (-not (Test-Path -LiteralPath $modelglotHome)) {
        Write-Host "No ModelGlot config directory at $modelglotHome; skipping purge."
        return
    }

    $commandText = @(
        "Remove-Item",
        "-LiteralPath",
        (Format-Argument $modelglotHome),
        "-Recurse",
        "-Force"
    ) -join " "
    Write-UiCommand "+ $commandText"
    if ($DryRun) {
        return
    }

    Remove-Item -LiteralPath $modelglotHome -Recurse -Force
    if (Test-Path -LiteralPath $modelglotHome) {
        throw "ModelGlot config directory still exists after deletion: $modelglotHome"
    }
}

if ($Help) {
    Show-Usage
    return
}
if ($RemainingArgs.Count -gt 0) {
    Show-Usage
    throw "Unknown option: $($RemainingArgs -join ' ')"
}
if ([string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
    throw "USERPROFILE is not set; cannot locate ModelGlot data."
}

Write-UiHeader
Write-UiImpactPanel

Write-Step "Checking for running ModelGlot processes"
Assert-NoModelGlotProcessesRunning

Write-Step "Locating the uv-managed ModelGlot installation"
Initialize-UvContext

Write-Step "Disconnecting ModelGlot editor/app integrations"
Disconnect-ModelGlotIntegrations

Write-Step "Removing ModelGlot-managed components"
Remove-ManagedComponents

Write-Step "Removing the components ModelGlot installed"
Remove-RecordedComponents

Write-Step "Removing ModelGlot uv tools"
Uninstall-ModelGlot

Write-Step "Applying the deferred teardown plan"
Apply-DeferredTeardown

Write-Step "Verifying ModelGlot entry points were removed"
Confirm-ModelGlotCommandsRemoved

Write-Step "Removing ModelGlot desktop shortcuts"
Remove-ModelGlotDesktopShortcuts

Write-Step "Removing ModelGlot notification identities"
Remove-ModelGlotAppUserModelId

Write-Step "Purging ModelGlot config and data from ~/.modelglot"
Purge-ModelGlotHome

Write-Host ""
if ($DryRun) {
    Write-UiText -Text "Dry run complete. No changes were made." -Tone "warn"
}
else {
    Write-UiText -Text "$($script:UiHeavyCheck) MODELGLOT has been uninstalled." -Tone "ok"
    Write-UiText -Text "The components ModelGlot installed were removed again; pre-existing installations were left in place." -Tone "dim"
    Write-UiText -Text "Your data, Node.js, npm, Python and shared PATH entries (~\.local\bin, the npm prefix) were kept." -Tone "dim"
}
