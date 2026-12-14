param([Parameter(Mandatory=$true)][string]$Tag)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
. (Join-Path $PSScriptRoot 'kd-initial-review/initial-stop-proof.ps1')
$root='C:\kd'
$preset=Join-Path $PSScriptRoot 'preset-fwt3.kd'
$report=Get-Content (Join-Path $root 'prep-report.json') -Raw | ConvertFrom-Json
if($report.Outcome -ne 'first_stop_not_confirmed' -or $report.Accepted -ne 0 -or
    -not $report.InitialStopBaseline -or -not $report.InitialStopStartToken -or
    $report.PresetSha1 -ne (Get-FileHash $preset -Algorithm SHA1).Hash){throw 'No retriable untouched prep report'}
$proof=Confirm-KdPrepInitialStop -Root $root -Baseline $report.InitialStopBaseline -StartToken $report.InitialStopStartToken -WaitResult $report.InitialStopWait
if(-not $proof.Ok){throw "Initial stop still unconfirmed: $($proof.Reason)"}
$boot=$proof.Status.BootId
$acks=@()
foreach($line in (Get-Content $preset)){
    if(-not $line.Trim() -or $line.TrimStart().StartsWith('#')){continue}
    $r=Invoke-KdSend -KdDir $root -Command $line -TimeoutSeconds 20
    $acks+=,$r
    if($r.ExitCode -ne 0 -or -not $r.Ack -or $r.BootId -ne $boot){throw 'Preset failed; no g'}
}
if($acks.Count -ne 28){throw 'Preset count mismatch'}
$bl=Invoke-KdSend -KdDir $root -Command 'bl' -TimeoutSeconds 10
if($bl.ExitCode -ne 0 -or -not $bl.Ack -or $bl.BootId -ne $boot){throw 'bl failed; no g'}
$report | Add-Member -NotePropertyName InitialStopRetryProof -NotePropertyValue $proof -Force
$report.Outcome='ready_no_go'; $report.ExitCode=0; $report.Accepted=28; $report.Rejected=0
$report.Message='Saved-baseline retry confirmed real break, ACK28 without Force'
$report.Lines=$acks; $report.Breakpoints=$bl.Output; $report.FinishedUtc=[DateTime]::UtcNow.ToString('o')
Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report
$acks | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $PSScriptRoot "../../runs/$Tag-initial-acks.json")
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'observe-fwt4.ps1') -Tag $Tag -Seconds 600
if($LASTEXITCODE -ne 0){throw 'Observer failed'}
