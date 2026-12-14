$ErrorActionPreference = 'Stop'
$copy = Join-Path $PSScriptRoot 'BCD.after-boot.inspection'
$hive = "HKLM\ELISH_BCD_AFTER_BOOT_$PID"
Start-Transcript -LiteralPath (Join-Path $PSScriptRoot 'BCD-after-boot.log') -Force | Out-Null
try {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'BCD.after-boot') -Destination $copy
    & reg.exe load $hive $copy
    if ($LASTEXITCODE -ne 0) { throw 'BCD copy load failed' }
    try {
        & reg.exe query "$hive\Description"
        if ($LASTEXITCODE -ne 0) { throw 'BCD Description query failed' }
    } finally { & reg.exe unload $hive }
} finally { Stop-Transcript | Out-Null }
