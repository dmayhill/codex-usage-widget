param([switch]$ResetPosition)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $PSScriptRoot
$Widget = Join-Path $Root "codex_usage_widget.py"
$Tried = New-Object System.Collections.Generic.List[string]
$DebugLauncher = $env:CODEX_USAGE_WIDGET_DEBUG -eq "1"

function Wait-On-Error {
    param([string]$Message)

    if (-not $DebugLauncher) {
        exit 1
    }

    Write-Host ""
    Write-Host $Message -ForegroundColor Red
    Write-Host ""
    Write-Host "Python candidates tried:"
    foreach ($Item in $Tried) {
        Write-Host "  - $Item"
    }
    Write-Host ""
    Read-Host "Press Enter to close"
}

# A PyInstaller parent can leak its bundled Tcl/Tk paths into this process.
# They are incompatible with the standalone Python runtime used by the widget.
Remove-Item Env:TCL_LIBRARY -ErrorAction SilentlyContinue
Remove-Item Env:TK_LIBRARY -ErrorAction SilentlyContinue

if ($DebugLauncher) {
    $PythonCandidates = @(
        (Join-Path $Root ".venv\Scripts\python.exe"),
        "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe",
        "python",
        "py",
        (Join-Path $Root ".venv\Scripts\pythonw.exe"),
        "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe",
        "pythonw"
    )
} else {
    # Quiet mode must never fall back to a console-subsystem Python executable.
    # The debug launcher intentionally includes those candidates above.
    $PythonCandidates = @(
        (Join-Path $Root ".venv\Scripts\pythonw.exe"),
        "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe",
        "pythonw"
    )
}

foreach ($Candidate in $PythonCandidates) {
    try {
        $Tried.Add($Candidate)
        $Command = Get-Command $Candidate -ErrorAction Stop
        $ProbeExecutable = $Command.Source
        if ([IO.Path]::GetFileName($ProbeExecutable) -ieq "pythonw.exe") {
            $ProbeExecutable = Join-Path (Split-Path -Parent $ProbeExecutable) "python.exe"
        }
        if (-not (Test-Path -LiteralPath $ProbeExecutable)) {
            $Tried.Add("$Candidate (matching python.exe not found for dependency check)")
            continue
        }
        & $ProbeExecutable -c "import pystray; from PIL import Image, ImageDraw" 2>$null
        if ($LASTEXITCODE -ne 0) {
            $Tried.Add("$Candidate (Pillow/pystray unavailable)")
            continue
        }
        $WidgetArgs = @($Widget)
        if ($ResetPosition) {
            $WidgetArgs += "--reset-position"
        }
        & $Command.Source @WidgetArgs
        $ExitCode = if ($null -eq $LASTEXITCODE) { 0 } else { $LASTEXITCODE }
        if ($ExitCode -ne 0) {
            Wait-On-Error "The widget exited with code $ExitCode."
        }
        exit $ExitCode
    } catch {
        $Tried.Add("$Candidate ($($_.Exception.Message))")
        continue
    }
}

Wait-On-Error "Could not find Python. Install Python 3, or run this with a project .venv."
exit 1
