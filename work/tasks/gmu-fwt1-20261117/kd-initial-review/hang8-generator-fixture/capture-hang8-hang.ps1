param(
 [Parameter(Mandatory=$true)][ValidateSet('HANG','SMMU')][string]$Event,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,39}$')][string]$Tag,
 [string]$KdDir='C:\kd',
 [switch]$ValidateOnly
)
$ErrorActionPreference='Stop'
if(-not $ValidateOnly -and $Event -eq 'HANG') {
 . (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
 $sourceBoot=Get-KdStatus $KdDir
 if(-not $sourceBoot.Alive -or $sourceBoot.EffectiveState -ne 'break'){throw 'Capture requires confirmed source boot stop'}
}
& (Join-Path $PSScriptRoot 'capture-hang8-base.ps1') -Event $Event -Tag $Tag -KdDir $KdDir -ValidateOnly:$ValidateOnly
if($ValidateOnly -or $Event -ne 'HANG'){return}
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$before=Get-KdStatus $KdDir
if(-not $before.Alive -or $before.EffectiveState -ne 'break' -or $before.BootId -ne $sourceBoot.BootId){throw 'Epoch requires same confirmed source boot stop'}
$proofCommand='.if (@pc == qcdxkm8250+0x1b798) { .if (@x20 == @$t18) { .echo [EPOCH-STOP-PROOF]; r pc; r x20 } .else { .echo [EPOCH-WRONG-H] } } .else { .echo [EPOCH-WRONG-PC] }'
$proof=Invoke-KdSend -KdDir $KdDir -Command $proofCommand -TimeoutSeconds 5
if($proof.ExitCode -ne 0 -or $proof.BootId -ne $before.BootId -or $proof.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[EPOCH-STOP-PROOF\]\s*$'){throw 'Epoch register proof failed'}
$pcMatch=[regex]::Match($proof.Output,'(?m)\bpc=([0-9a-fA-F]{16})\b')
$hMatch=[regex]::Match($proof.Output,'(?m)\bx20=([0-9a-fA-F]{16})\b')
if(-not $pcMatch.Success -or -not $hMatch.Success){throw 'Epoch registers unavailable'}
& python.exe (Join-Path $PSScriptRoot 'write_capture_epoch8.py') --tag $Tag --kd-dir $KdDir --boot-id $before.BootId --h-address $hMatch.Groups[1].Value --stop-pc $pcMatch.Groups[1].Value
if($LASTEXITCODE -ne 0){throw 'Epoch file creation failed'}
& python.exe (Join-Path $PSScriptRoot 'buffer-review/HANG8/capture_ib_ram.py') --kd-dir $KdDir --tag $Tag --boot-id $before.BootId --seconds 25
if($LASTEXITCODE -ne 0){throw 'IB capture has unresolved transport or state; leave stopped'}
$after=Get-KdStatus $KdDir
if(-not $after.Alive -or $after.EffectiveState -ne 'break' -or $after.BootId -ne $before.BootId -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'State changed or unresolved request after IB capture'}
'CAPTURE_OK_HANG2; see walk manifest for optional result'
