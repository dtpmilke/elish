param([int]$BootId=11)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$root='C:/kd'
$dest=Join-Path $PSScriptRoot 'kd-02/preset.kd'
$report=Get-Content C:/kd/prep-report.json -Raw | ConvertFrom-Json
if ($report.Accepted -ne 0 -or $report.Outcome -ne 'first_stop_not_in_status' -or $report.PresetSha1 -ne (Get-FileHash $dest -Algorithm SHA1).Hash) { throw 'Unexpected prep report' }
$s=Get-KdStatus $root
if ($s.BootId -ne $BootId -or $s.EffectiveState -ne 'break') {throw 'Fresh break required'}
$pc=Invoke-KdSend -KdDir $root -Command '.if (@pc==nt!DebugService2+8) { .echo R19_INITIAL_STOP_OK }'
if ($pc.ExitCode -ne 0 -or $pc.Output -notmatch '(?m)^(?:[0-9a-f]+: kd> )?R19_INITIAL_STOP_OK\s*$') {throw 'Initial stop mismatch'}
$report.BootId=$s.BootId
foreach ($cmd in (Get-Content $dest)) {
 if (!$cmd.Trim()) {continue}
 $r=Invoke-KdSend -KdDir $root -Command $cmd -TimeoutSeconds 30
 if ($r.ExitCode -ne 0 -or $r.BootId -ne $BootId) {throw "Failed: $cmd"}
 $report.Lines+=@([pscustomobject]@{Command=$cmd;Result='accepted';ExitCode=0;Errors=@()})
 $report.Accepted++
}
$bl=Invoke-KdSend -KdDir $root -Command 'bl'
if ($bl.ExitCode -ne 0 -or $bl.BootId -ne $BootId) {throw 'Cannot verify breakpoints'}
$report.Breakpoints=$bl.Output
foreach($id in 14,15,16,17,21,22,23) {
 if ($bl.Output -notmatch "(?m)(?:^|kd>\s*)\s*$id\s+e\s") {throw "Missing breakpoint $id"}
}
$g=Invoke-KdSend -KdDir $root -Continue -TimeoutSeconds 30
if ($g.ExitCode -ne 3 -or $g.BootId -ne $BootId) {throw 'Continue not confirmed'}
$report.Outcome='go_sent'
$report.ExitCode=0
$report.Go=$g
$report.Message='Confirmed delayed initial break and verified preset'
$report.FinishedUtc=[datetime]::UtcNow.ToString('o')
Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report
