# kd-start.ps1 - start kdwrap v3 hidden for C:\kd when NO wrapper is alive (2026-11-11).
# kd-restart.ps1 is stale: it passes -KdExe, which kdwrap v3 does not accept.
# Never use this to replace a wrapper that serves a live debug boot: stop it only in no_debuggee (C:\kd\stop).
param([string]$KdDir = 'C:\kd', [int]$TimeoutSeconds = 30)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'kdv3-lib.ps1')
$st = Get-KdStatus $KdDir
if ($st.Alive) { Write-Output ("REFUSED: wrapper alive pid " + $st.WrapperPid + " state " + $st.EffectiveState); exit 2 }
Remove-Item -LiteralPath (Join-Path $KdDir 'in.txt') -Force -ErrorAction SilentlyContinue
$wrapper = Join-Path $PSScriptRoot 'kdwrap.ps1'
$argl = "-NoProfile -ExecutionPolicy Bypass -File `"$wrapper`" -KdDir `"$KdDir`""
$proc = Start-Process powershell -ArgumentList $argl -WindowStyle Hidden -PassThru
$dl = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
while ([DateTime]::UtcNow -lt $dl) {
    if ($proc.HasExited) { Write-Output ("FAILED: kdwrap exited rc=" + $proc.ExitCode); exit 1 }
    $s2 = Get-KdStatus $KdDir
    if ($s2.Alive -and $s2.EffectiveState -eq 'no_debuggee' -and $s2.WrapperPid -eq $proc.Id) { Write-Output ("OK no_debuggee wrapper pid " + $proc.Id + " boot " + $s2.BootId); exit 0 }
    Start-Sleep -Milliseconds 300
}
Write-Output ("TIMEOUT: wrapper pid " + $proc.Id + " did not reach no_debuggee"); exit 1
