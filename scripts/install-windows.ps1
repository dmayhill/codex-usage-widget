$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = Split-Path -Parent $PSScriptRoot
$Uv = Join-Path $env:USERPROFILE ".local\bin\uv.exe"
$VersionFile = Join-Path $ScriptDir "dependency-versions.ps1"

if (-not (Test-Path -LiteralPath $VersionFile)) {
    throw "Dependency version source was not found: $VersionFile"
}
. $VersionFile

function Command-Exists {
    param([string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

Write-Host "Codex Usage Widget installer"
Write-Host ""

if (Command-Exists "uv") {
    $UvCommand = (Get-Command "uv").Source
} elseif (Test-Path -LiteralPath $Uv) {
    $UvCommand = $Uv
} else {
    Write-Host "uv is required but was not found. Install it manually, then rerun this script:"
    Write-Host "  https://docs.astral.sh/uv/getting-started/installation/"
    Write-Host ""
    Write-Host "Official Windows package-manager option:"
    Write-Host "  winget install --id=astral-sh.uv -e"
    exit 1
}

& $UvCommand tool install --force "codex-cli-usage==$CodexCliUsageVersion"
if ($LASTEXITCODE -ne 0) {
    throw "Could not install codex-cli-usage==$CodexCliUsageVersion."
}

$Venv = Join-Path $Root ".venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & $UvCommand venv --python 3.12 $Venv
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the widget Python environment at $Venv."
    }
}
& $UvCommand pip install --python $VenvPython "Pillow>=10.0" "pystray>=0.19.5"
if ($LASTEXITCODE -ne 0) {
    throw "Could not install the widget tray dependencies."
}

Write-Host ""
Write-Host "Checking codex-cli-usage..."
if (Command-Exists "codex-cli-usage") {
    & (Get-Command "codex-cli-usage").Source json
} elseif (Test-Path -LiteralPath (Join-Path $env:USERPROFILE ".local\bin\codex-cli-usage.exe")) {
    & (Join-Path $env:USERPROFILE ".local\bin\codex-cli-usage.exe") json
} else {
    & $UvCommand tool run --from "codex-cli-usage==$CodexCliUsageVersion" codex-cli-usage json
}
if ($LASTEXITCODE -ne 0) {
    throw "codex-cli-usage did not return usage JSON."
}

$AgyCommand = $null
$AgyLocalExe = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"
$AgyCandidates = @(
    $AgyLocalExe,
    (Join-Path $env:USERPROFILE ".local\bin\agy.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\antigravity\bin\agy.exe")
)

Write-Host ""
Write-Host "Checking Antigravity CLI (agy)..."
if (Command-Exists "agy") {
    $AgyCommand = (Get-Command "agy").Source
} else {
    foreach ($Candidate in $AgyCandidates) {
        if (Test-Path -LiteralPath $Candidate) {
            $AgyCommand = $Candidate
            break
        }
    }
}

if ($AgyCommand) {
    $PreviousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $AgyCommand -p /usage --output-format json | Out-Null
        $AgyExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $PreviousErrorAction
    }
    if ($AgyExitCode -ne 0) {
        Write-Warning "agy -p /usage --output-format json did not return usage data yet."
        Write-Host "Run agy to sign in to your Antigravity account, then verify usage output."
    } else {
        Write-Host "Antigravity usage data is ready."
    }
} else {
    Write-Warning "agy was not found. Skipping Antigravity CLI check; Codex setup succeeded."
    Write-Host "To enable Antigravity usage tracking, install the official Antigravity CLI (agy) manually:"
    Write-Host "  https://antigravity.google/docs/cli/reference.md"
}

Write-Host ""
Write-Host "Install complete."
Write-Host "Run the widget with:"
Write-Host "  $Root\start-codex-usage-widget.vbs"
