$ErrorActionPreference = 'Stop'
$root = 'C:\elish-pc'
$kd = Join-Path $root 'work\tasks\gpu-stabilize-followup-20261204\kd-dwm-builder-20261205f\kd-session'
$p = Start-Process powershell -WindowStyle Hidden -PassThru -ArgumentList @(
    '-NoProfile','-ExecutionPolicy','Bypass','-File', (Join-Path $root 'tools\kd-v3\kdwrap.ps1'),
    '-KdDir', $kd
)
Write-Output ("WRAPPER_PID={0}" -f $p.Id)
