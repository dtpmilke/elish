param([Parameter(Mandatory=$true)][string]$Tag)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$root='C:\kd'
$preset=Join-Path $PSScriptRoot 'preset-fwt3.kd'
$report=Get-Content (Join-Path $root 'prep-report.json') -Raw | ConvertFrom-Json
$state=Get-KdStatus $root
$log=Get-Content (Join-Path $root 'out.log') -Raw
$starts=[regex]::Matches($log, '(?m)^>>> kdwrap v3 start[^\r\n]*')
if ($starts.Count -eq 0 -or $starts[$starts.Count-1].Value -notmatch ('wrapper='+$state.WrapperPid+'\s')) { throw 'Fresh wrapper banner mismatch' }
$log=$log.Substring($starts[$starts.Count-1].Index)
if (-not $state.Alive -or $state.EffectiveState -notin @('connected','break') -or
    $report.Outcome -ne 'first_stop_not_confirmed' -or $report.Message -ne 'initial_symbol_missing' -or
    -not $report.WrapperStarted -or $report.Accepted -ne 0 -or $report.BootId -ne $state.BootId -or
    $report.PresetSha1 -ne (Get-FileHash $preset -Algorithm SHA1).Hash -or
    $log -notmatch '(?m)^Kernel Debugger connection established[^\r\n]*\r?$' -or
    $log -notmatch '(?m)^nt!DebugService2\+0x8:\s*$' -or
    $log -match '(?m)^>>>\s*(g|gh|gn|p|t)(?:\s|$)' -or
    (Test-Path (Join-Path $root 'blocked-request.json'))) {
    [ordered]@{ Alive=$state.Alive; State=$state.EffectiveState; Outcome=$report.Outcome; Message=$report.Message;
        Fresh=$report.WrapperStarted; Accepted=$report.Accepted; Boot="$($report.BootId)/$($state.BootId)";
        HashMatch=($report.PresetSha1 -eq (Get-FileHash $preset -Algorithm SHA1).Hash);
        Connection=($log -match '(?m)^Kernel Debugger connection established[^\r\n]*\r?$');
        Symbol=($log -match '(?m)^nt!DebugService2\+0x8:\s*$');
        Continued=($log -match '(?m)^>>>\s*(g|gh|gn|p|t)(?:\s|$)') } | ConvertTo-Json
    throw 'Not the untouched refused initial stop'
}
$nonce='__FWT4_INITIAL_'+[Guid]::NewGuid().ToString('N')+'__'
$probe=Invoke-KdSend -KdDir $root -Command ('.echo '+$nonce) -Force:($state.EffectiveState -eq 'connected') -TimeoutSeconds 10
if ($probe.ExitCode -ne 0 -or -not $probe.Consumed -or -not $probe.Ack -or $probe.BootId -ne $state.BootId -or
    $probe.Output -notmatch [regex]::Escape($nonce)) { throw 'Nonce not confirmed' }
Start-Sleep -Milliseconds 600
$now=Get-KdStatus $root
if (-not $now.Alive -or $now.EffectiveState -ne 'break' -or $now.BootId -ne $state.BootId -or
    $now.WrapperPid -ne $state.WrapperPid -or $now.KdPid -ne $state.KdPid) { throw 'Need same-session confirmed break' }
$acks=@()
foreach ($line in (Get-Content $preset)) {
    if (-not $line.Trim() -or $line.TrimStart().StartsWith('#')) { continue }
    $result=Invoke-KdSend -KdDir $root -Command $line -TimeoutSeconds 20
    $acks+=,$result
    if ($result.ExitCode -ne 0 -or -not $result.Ack -or $result.BootId -ne $state.BootId) { throw 'Preset refused; no g sent' }
}
if ($acks.Count -ne 28) { throw 'Unexpected preset count' }
$bl=Invoke-KdSend -KdDir $root -Command 'bl' -TimeoutSeconds 10
if ($bl.ExitCode -ne 0 -or -not $bl.Ack -or $bl.BootId -ne $state.BootId) { throw 'bl unconfirmed' }
$report.Outcome='ready_no_go'
$report.ExitCode=0
$report.Accepted=28
$report.Rejected=0
$report.Message='Recovered fresh initial stop via nonce ACK and real break; preset ACK28, no forced preset'
$report.Lines=$acks
$report.Breakpoints=$bl.Output
$report.FinishedUtc=[DateTime]::UtcNow.ToString('o')
Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report
$acks | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $PSScriptRoot "../../runs/$Tag-initial-acks.json")
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'observe-fwt3.ps1') -Tag $Tag -Seconds 180
if ($LASTEXITCODE -ne 0) { throw 'Observer failed; inspect KD state' }
