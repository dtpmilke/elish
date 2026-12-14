$ErrorActionPreference = 'Stop'
$source = 'C:\elish-pc\work\runs\hive-bak-20261107\SYSTEM'
$copy = Join-Path $PSScriptRoot "old-system-$PID.hiv"
$mount = "HKLM\ELISH_TOUCH_OLD_$PID"
Start-Transcript -LiteralPath (Join-Path $PSScriptRoot 'old-touch.log') -Force | Out-Null
try {
    Copy-Item -LiteralPath $source -Destination $copy
    & reg.exe load $mount $copy
    if ($LASTEXITCODE -ne 0) { throw 'Reference hive load failed' }
    try { & reg.exe query "$mount\ControlSet001\Services\nvtbb" }
    finally { & reg.exe unload $mount }
} finally { Stop-Transcript | Out-Null }
