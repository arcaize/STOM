param(
    [string]$TargetRoot = "",
    [string]$PatchPath = "",
    [string]$CheckScript = ""
)

$ErrorActionPreference = "Stop"

if (-not $TargetRoot) {
    $TargetRoot = (Get-Location).Path
}

if (-not $PatchPath) {
    $PatchPath = Join-Path $PSScriptRoot "backfinder_memory_safe.patch"
}
if (-not $CheckScript) {
    $CheckScript = Join-Path $PSScriptRoot "check_backfinder_patch.ps1"
}

function Resolve-Tool {
    param([string[]]$Candidates)
    foreach ($Candidate in $Candidates) {
        if ([System.IO.Path]::IsPathRooted($Candidate) -and (Test-Path -LiteralPath $Candidate)) {
            return $Candidate
        }
        $Command = Get-Command $Candidate -ErrorAction SilentlyContinue
        if ($Command) {
            return $Command.Source
        }
    }
    throw "Required tool not found: $($Candidates -join ', ')"
}

if (-not (Test-Path -LiteralPath $TargetRoot)) {
    throw "TargetRoot does not exist: $TargetRoot"
}
if (-not (Test-Path -LiteralPath $PatchPath)) {
    throw "Patch file does not exist: $PatchPath"
}
if (-not (Test-Path -LiteralPath $CheckScript)) {
    throw "Check script does not exist: $CheckScript"
}

& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckScript -TargetRoot $TargetRoot
if ($LASTEXITCODE -eq 0) {
    Write-Host "Patch is already applied. Nothing to do."
    exit 0
}

$BackfinderPath = Join-Path $TargetRoot "backtest\backfinder.py"
$TexteditPath = Join-Path $TargetRoot "ui\update_widget\update_textedit.py"
foreach ($RequiredPath in @($BackfinderPath, $TexteditPath)) {
    if (-not (Test-Path -LiteralPath $RequiredPath)) {
        throw "Required target file does not exist: $RequiredPath"
    }
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupRoot = Join-Path $PSScriptRoot "backups\$Timestamp"
New-Item -ItemType Directory -Force -Path (Join-Path $BackupRoot "backtest") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $BackupRoot "ui\update_widget") | Out-Null
Copy-Item -LiteralPath $BackfinderPath -Destination (Join-Path $BackupRoot "backtest\backfinder.py") -Force
Copy-Item -LiteralPath $TexteditPath -Destination (Join-Path $BackupRoot "ui\update_widget\update_textedit.py") -Force
Write-Host "Backup created: $BackupRoot"

$Git = Resolve-Tool @(
    "C:\Users\Arcaize\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\git\cmd\git.exe",
    "git"
)

Push-Location $TargetRoot
try {
    & $Git apply --check --ignore-space-change --ignore-whitespace $PatchPath
    if ($LASTEXITCODE -ne 0) {
        throw "Patch context check failed. Target files were not modified."
    }
    & $Git apply --ignore-space-change --ignore-whitespace $PatchPath
    if ($LASTEXITCODE -ne 0) {
        throw "Patch apply failed. Restore from backup if needed: $BackupRoot"
    }
}
finally {
    Pop-Location
}

$Python = Resolve-Tool @(
    "D:\PYTHON_3_13\python.exe",
    "C:\Users\Arcaize\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe",
    "python"
)
$PycachePrefix = Join-Path $PSScriptRoot "tmp_pycache"
New-Item -ItemType Directory -Force -Path $PycachePrefix | Out-Null
$env:PYTHONPYCACHEPREFIX = $PycachePrefix
& $Python -m py_compile $BackfinderPath $TexteditPath
if ($LASTEXITCODE -ne 0) {
    throw "py_compile failed after patch apply. Backup is available: $BackupRoot"
}

& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckScript -TargetRoot $TargetRoot
if ($LASTEXITCODE -ne 0) {
    throw "Final patch check failed. Backup is available: $BackupRoot"
}

Write-Host "Patch applied and verified."
exit 0
