param([Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9-]{1,47}$')][string]$Tag)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$root='C:\kd'
$state=Get-KdStatus $root
if (-not $state.Alive -or $state.EffectiveState -ne 'break') { throw 'Need confirmed stop' }
if (Test-Path (Join-Path $root 'blocked-request.json')) { throw 'Unresolved KD request' }
if (Get-ChildItem (Join-Path $root 'log') -Filter "$Tag-*.bin") { throw 'Tag already used' }
$actions=Get-Content (Join-Path $PSScriptRoot 'fwt2-hfi-capture.kdc') |
    Where-Object { $_.Trim() -and -not $_.StartsWith('#') } |
    ForEach-Object { $_.Replace('C:/kd/log/fwt2-', "C:/kd/log/$Tag-") }
$command='.if (@$t18 != 0) { '+($actions -join '; ')+'; .echo [FWT4-SNAPSHOT-END] } .else { .echo [FWT4-NO-H] }'
$test=Test-KdCommandLine -Line $command -AllowDanger
if (-not $test.Ok) { throw ($test.Errors -join ',') }
$result=Invoke-KdSend -KdDir $root -Command $command -AllowDanger -TimeoutSeconds 25
$result | ConvertTo-Json -Depth 8
if ($result.ExitCode -ne 0 -or $result.BootId -ne $state.BootId -or $result.Output -notmatch '\[FWT4-SNAPSHOT-END\]') { throw 'Snapshot not confirmed' }
$parts=@{'hfi-q118'=0x90;'hfi-q120obj'=0x100;'hfi-qdata'=0x3000;'gmu-log'=0x4000;'ring-hfi-l0'=0x2800;'ring-hfi-l1'=0x780;'H'=0x1c00}
foreach($part in $parts.Keys){if((Get-Item (Join-Path $root "log/$Tag-$part.bin")).Length -ne $parts[$part]){throw "Wrong size $part"}}
'SNAPSHOT_OK_NOT_A_TIMEOUT_CAPTURE'
