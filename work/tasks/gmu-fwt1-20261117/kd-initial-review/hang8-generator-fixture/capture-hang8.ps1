param([Parameter(Mandatory=$true)][ValidateSet('HANG','SMMU')][string]$Event,[Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,39}$')][string]$Tag,[string]$KdDir='C:\kd',[switch]$ValidateOnly)
$ErrorActionPreference='Stop'
if($Event -eq 'HANG'){
 & (Join-Path $PSScriptRoot 'capture-hang8-hang.ps1') -Event HANG -Tag $Tag -KdDir $KdDir -ValidateOnly:$ValidateOnly
 return
}
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
if(-not $ValidateOnly){
 $sourceBoot=Get-KdStatus $KdDir
 if(-not $sourceBoot.Alive -or $sourceBoot.EffectiveState -ne 'break'){throw 'Need confirmed source SMMU stop'}
}
& (Join-Path $PSScriptRoot 'capture-smmu3.ps1') -Tag $Tag -KdDir $KdDir -ValidateOnly:$ValidateOnly
if($ValidateOnly){return}
$before=Get-KdStatus $KdDir
if(-not $before.Alive -or $before.EffectiveState -ne 'break' -or $before.BootId -ne $sourceBoot.BootId){throw 'SMMU source epoch changed'}
foreach($name in 'H','gpuring','mmu-readback','memstore','faultinfo'){
 if(-not (Test-Path (Join-Path $KdDir "log/$Tag-$name.bin"))){"SMMU3_CORE_ONLY missing $name; no optional physical walk";return}
}
$h='poi(poi(@x21+0x20)+0x638)'
$cmd='.echo [SMMU-EPOCH-STOP-PROOF]; r pc; r x21; r $t18'
$guards=@('@pc == qcdxkm8250+0x3bac','$vvalid(@x21,0x3c)','dwo(@x21+0x38) == 0','$vvalid(poi(@x21+0x20),0x640)',('@$t18 == '+$h))
foreach($condition in $guards[($guards.Count-1)..0]){$cmd='.if ('+$condition+') { '+$cmd+' } .else { .echo [SMMU-EPOCH-REJECT] }'}
$proof=Invoke-KdSend -KdDir $KdDir -Command $cmd -TimeoutSeconds 5
if($proof.ExitCode -ne 0 -or $proof.BootId -ne $before.BootId -or $proof.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[SMMU-EPOCH-STOP-PROOF\]\s*$'){throw 'SMMU source proof failed'}
$pcMatch=[regex]::Match($proof.Output,'\bpc=([0-9a-fA-F]{16})\b')
$ctxMatch=[regex]::Match($proof.Output,'\bx21=([0-9a-fA-F]{16})\b')
$hMatch=[regex]::Match($proof.Output,'\$t18=([0-9a-fA-F]{16})\b')
if(-not $pcMatch.Success -or -not $ctxMatch.Success -or -not $hMatch.Success){throw 'SMMU epoch registers unavailable'}
& python.exe (Join-Path $PSScriptRoot 'write_smmu_epoch.py') --tag $Tag --kd-dir $KdDir --boot-id $before.BootId --h-address $hMatch.Groups[1].Value --context-address $ctxMatch.Groups[1].Value --stop-pc $pcMatch.Groups[1].Value
if($LASTEXITCODE -ne 0){throw 'SMMU epoch file failed'}
& python.exe (Join-Path $PSScriptRoot 'buffer-review/HANG8/capture_ib_ram.py') --kd-dir $KdDir --tag $Tag --boot-id $before.BootId --seconds 25
if($LASTEXITCODE -ne 0){throw 'SMMU IB transport unresolved; leave stopped'}
$after=Get-KdStatus $KdDir
if(-not $after.Alive -or $after.EffectiveState -ne 'break' -or $after.BootId -ne $before.BootId -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'SMMU broker state changed or unresolved'}
'CAPTURE_OK_HANG3_SMMU; see optional walk manifest'
