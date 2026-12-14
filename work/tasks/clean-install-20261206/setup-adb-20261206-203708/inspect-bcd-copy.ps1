$ErrorActionPreference = 'Stop'
$inputPath = Join-Path $PSScriptRoot 'BCD-esp-copy'
$inspection = Join-Path $PSScriptRoot 'BCD-inspection-copy'
$report = Join-Path $PSScriptRoot 'BCD-inspection.log'
Copy-Item -LiteralPath $inputPath -Destination $inspection -Force
Start-Transcript -LiteralPath $report -Force | Out-Null
try {
    & bcdedit.exe /store $inspection /enum all
    "BCDEDIT_EXIT=$LASTEXITCODE"
    $key = "HKLM\ELISH_READ_BCD_$PID"
    & reg.exe load $key $inspection
    if ($LASTEXITCODE -ne 0) { throw 'BCD copy cannot be loaded as a hive' }
    try { & reg.exe query "$key\Description" }
    finally { & reg.exe unload $key }
    & reg.exe query 'HKLM\BCD00000000\Description'
} finally { Stop-Transcript | Out-Null }
