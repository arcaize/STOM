param(
    [string]$TargetRoot = ""
)

$ErrorActionPreference = "Stop"
$Sentinel = "CODEX_BACKFINDER_SAFE_CHUNK_V1"
$Checks = New-Object System.Collections.Generic.List[object]

if (-not $TargetRoot) {
    $TargetRoot = (Get-Location).Path
}

function Add-Check {
    param(
        [string]$Name,
        [bool]$Ok,
        [string]$Detail = ""
    )
    $script:Checks.Add([pscustomobject]@{
        Name = $Name
        Ok = $Ok
        Detail = $Detail
    }) | Out-Null
}

function Read-Utf8 {
    param([string]$Path)
    return [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
}

$BackfinderPath = Join-Path $TargetRoot "backtest\backfinder.py"
$TexteditPath = Join-Path $TargetRoot "ui\update_widget\update_textedit.py"

Add-Check "target root exists" (Test-Path -LiteralPath $TargetRoot) $TargetRoot
Add-Check "backfinder.py exists" (Test-Path -LiteralPath $BackfinderPath) $BackfinderPath
Add-Check "update_textedit.py exists" (Test-Path -LiteralPath $TexteditPath) $TexteditPath

$BackfinderText = ""
$TexteditText = ""
if (Test-Path -LiteralPath $BackfinderPath) { $BackfinderText = Read-Utf8 $BackfinderPath }
if (Test-Path -LiteralPath $TexteditPath) { $TexteditText = Read-Utf8 $TexteditPath }

Add-Check "backfinder sentinel" ($BackfinderText.Contains($Sentinel)) $Sentinel
Add-Check "textedit sentinel" ($TexteditText.Contains($Sentinel)) $Sentinel
Add-Check "chunk row constant" ($BackfinderText -match "BF_CHUNK_ROWS\s*=\s*1000") "BF_CHUNK_ROWS = 1000"
Add-Check "progress row constant" ($BackfinderText -match "BF_PROGRESS_ROWS\s*=\s*500") "BF_PROGRESS_ROWS = 500"
Add-Check "chunk save helper" ($BackfinderText.Contains("def _save_back_chunk")) "_save_back_chunk"
Add-Check "partial table marker" ($BackfinderText.Contains("__partial")) "__partial"
Add-Check "final rename" ($BackfinderText.Contains("ALTER TABLE") -and $BackfinderText.Contains("RENAME TO")) "ALTER TABLE ... RENAME TO"
Add-Check "no full data2 UI append" (-not ($BackfinderText -match "wq\.put\(\([^)]*data2\)")) "data2 is not sent directly to UI"
Add-Check "UI text limit constant" ($TexteditText -match "BF_MAX_UI_TEXT_CHARS\s*=\s*4000") "BF_MAX_UI_TEXT_CHARS = 4000"
Add-Check "UI summarize helper" ($TexteditText.Contains("def _summarize_backtest_text")) "_summarize_backtest_text"
Add-Check "UI truncation marker" ($TexteditText.Contains("truncated backtest log")) "truncated backtest log"

$Failed = $false
foreach ($Check in $Checks) {
    $Status = if ($Check.Ok) { "OK" } else { "FAIL" }
    $Line = "[{0}] {1}" -f $Status, $Check.Name
    if ($Check.Detail) { $Line = "{0} - {1}" -f $Line, $Check.Detail }
    Write-Host $Line
    if (-not $Check.Ok) { $Failed = $true }
}

if ($Failed) {
    Write-Error "BackFinder safe chunk patch is not fully applied."
    exit 1
}

Write-Host "BackFinder safe chunk patch is present."
exit 0
