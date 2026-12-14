param(
 [Parameter(Mandatory=$true)][ValidateSet('HANG','SMMU')][string]$Event,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,39}$')][string]$Tag,
 [string]$KdDir='C:\kd',
 [switch]$ValidateOnly
)
$ErrorActionPreference='Stop'
if ($Event -eq 'SMMU') {
 & (Join-Path $PSScriptRoot 'capture-fwt3.ps1') -Event SMMU -Tag $Tag -KdDir $KdDir -ValidateOnly:$ValidateOnly
 return
}
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$base=$KdDir.Replace('\','/')+'/log/'+$Tag+'-'
$actions=@(
 '.echo [HANG-CAPTURE]', '.echo [MMU-READBACK-MAY-BE-STALE]', 'r', 'dq @$t18+0x13e0 L2', 'dq @$t18+0x1370 L4',
 'dq @$t18+0x12c8 L8', 'dd @$t18+0x196c L2',
 ('.writemem '+$base+'H.bin @$t18 L?0x1c00'),
 ('.if ($vvalid(poi(@$t18+0x1378),0x18)) { .writemem '+$base+'mmu-readback.bin poi(@$t18+0x1378) L?0x18 } .else { .echo [READBACK-NOT-MAPPED] }'),
 ('.if ($vvalid(poi(@$t18+0x12d8),0x10000)) { .writemem '+$base+'gpuring.bin poi(@$t18+0x12d8) L?0x10000 } .else { .echo [GPURING-NOT-MAPPED] }'),
 ('.writemem '+$base+'ring-hang-l0.bin poi(qcdxkm8250+0x1c6b80) L?0x2800'),
 ('.writemem '+$base+'ring-hang-l1.bin poi(qcdxkm8250+0x1c6c18) L?0x780'),
 ('.writemem '+$base+'ring-hang-l2.bin poi(qcdxkm8250+0x1c6c58) L?0x280'),
 ('.if (dwo(@$t18+0x1b60) == 0) { .if (poi(@$t18+0x19e8) == (poi(@$t18+0x298)+0x18)) { .if ($vvalid(poi(@$t18+0x298),0x1c)) { .writemem '+$base+'memstore-rptr.bin poi(@$t18+0x298) L?0x1c } .else { .echo [RPTR-MEMSTORE-NOT-MAPPED] } } .else { .echo [RPTR-IDENTITY-REJECT] } } .else { .echo [RPTR-BRANCH-UNSUPPORTED] }'),
 ('.if ($vvalid(poi(@$t18+0x12c8),0x10)) { .if (dwo(poi(@$t18+0x12c8)) == 0x4000) { .writemem '+$base+'ring-state.bin poi(@$t18+0x12c8) L?0x10 } .else { .echo [RING-HEADER-CAPACITY-REJECT] } } .else { .echo [RING-HEADER-NOT-MAPPED] }'),
 '.echo [HANG-CAPTURE-END]'
)
$command=$actions -join '; '
$guards=@('@pc == qcdxkm8250+0x1b798','dwo(qcdxkm8250+0x1b794) == 0x52815f60','@w0 == 0xafb','@x20 != 0','(@x20 >> 0n48) == 0xffff','(@x20 & 7) == 0','@$t18 == @x20','$vvalid(@$t18,0x1c00)')
foreach($condition in $guards[($guards.Count-1)..0]) { $command='.if ('+$condition+') { '+$command+' } .else { .echo [HANG-WRONG-STOP] }' }
$test=Test-KdCommandLine -Line $command -AllowDanger
if(-not $test.Ok){throw ($test.Errors -join ',')}
$extraCommands=@(
 ('r $t10 = poi(@$t18+0x1580); .if (@$t10 != 0) { .if ((@$t10 >> 0n48) == 0xffff) { .if ((@$t10 & 7) == 0) { .if ($vvalid(@$t10,0x220)) { r $t11 = poi(@$t10+0xc8); r $t12 = poi(@$t10+0x120); .if (poi(@$t18+0x228) == qcdxkm8250+0x26a170) { .if (poi(@$t18+0x230) == qcdxkm8250+0x26a220) { .if (dwo(@$t10+0xc0) == 0x30b8) { .if (poi(@$t10+0xe0) != 0) { .if (dwo(@$t10+0x128) == 3) { .if (@$t11 != 0) { .if ((@$t11 >> 0n48) == 0xffff) { .if ((@$t11 & 7) == 0) { .if ($vvalid(@$t11,0x30b8)) { .if (poi(@$t10+0x108) == @$t11) { .if (poi(@$t10+0x118) == (@$t11+0x18)) { .if ((qwo(@$t18+0x1080) & 0x1000) != 0) { r $t13 = qcdxkm8250+0x1bc010; r $t14 = 2 } .else { r $t13 = qcdxkm8250+0x1bbf90; r $t14 = 1 }; .if (@$t12 == @$t13) { .if (dwo(@$t10) == @$t14) { .if ($vvalid(@$t12,0x60)) { .if (dwo(@$t12+0x0) == 0) { .if (dwo(@$t12+0x8) == 0x400) { .if (poi(@$t12+0x18) == (@$t11+0xb0)) { .if (dwo(@$t12+0x20) == 1) { .if (dwo(@$t12+0x28) == 0x400) { .if (poi(@$t12+0x38) == (@$t11+0x10b0)) { .if (dwo(@$t12+0x40) == 2) { .if (dwo(@$t12+0x48) == 0x400) { .if (poi(@$t12+0x58) == (@$t11+0x20b0)) { .writemem '+$base+'hfi-q118.bin @$t11+0x18 L?0x90; .writemem '+$base+'hfi-q120obj.bin @$t10+0x120 L?0x100; .writemem '+$base+'hfi-qdata.bin @$t11+0xb0 L?0x3000; .echo [HFI-HOST-QUEUE-CAPTURE-END] } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-PROFILE-REJECT] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] } } .else { .echo [HFI-QUEUE-UNAVAILABLE] }; .echo [HFI-SUPPLEMENT-END]'),
 ('.if (dwo(@$t18+0x1a40) == 0x4000) { .if (poi(@$t18+0x1a60) != 0) { .if (poi(@$t18+0x1a48) != 0) { .if ((poi(@$t18+0x1a48) >> 0n48) == 0xffff) { .if ($vvalid(poi(@$t18+0x1a48),0x4000)) { .writemem '+$base+'gmu-log.bin poi(@$t18+0x1a48) L?0x4000; .echo [GMU-HOST-LOG-CAPTURE-END] } .else { .echo [GMU-HOST-LOG-UNAVAILABLE] } } .else { .echo [GMU-HOST-LOG-UNAVAILABLE] } } .else { .echo [GMU-HOST-LOG-UNAVAILABLE] } } .else { .echo [GMU-HOST-LOG-UNAVAILABLE] } } .else { .echo [GMU-HOST-LOG-UNAVAILABLE] }; .echo [HFI-SUPPLEMENT-END]')
)
$extraGuarded=@()
foreach($extra in $extraCommands){
 foreach($condition in $guards[($guards.Count-1)..0]){$extra='.if ('+$condition+') { '+$extra+' } .else { .echo [HANG-WRONG-STOP] }'}
 $extraTest=Test-KdCommandLine -Line $extra -AllowDanger
 if(-not $extraTest.Ok -or $extra.Length -gt 3900){throw "Invalid/oversize HFI supplement length=$($extra.Length) errors=$($extraTest.Errors -join ',')"}
 $extraGuarded+=,$extra
}
if($command.Length -gt 3900){throw 'Oversize core command'}
if($ValidateOnly){"VALIDATED HANG $($command.Length) characters; EXTRAS $(($extraGuarded | ForEach-Object {$_.Length}) -join ',')";return}

$state=Get-KdStatus $KdDir
if(-not $state.Alive -or $state.EffectiveState -ne 'break' -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'Need confirmed stop without pending request'}
if(Get-ChildItem (Join-Path $KdDir 'log') -Filter "$Tag-*.bin"){throw 'Capture tag already used'}
$result=Invoke-KdSend -KdDir $KdDir -Command $command -AllowDanger -TimeoutSeconds 25
$result|ConvertTo-Json -Depth 8
if($result.ExitCode -ne 0 -or $result.BootId -ne $state.BootId -or $result.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[HANG-CAPTURE-END\]\s*$'){throw 'HANG capture not confirmed'}
$expected=@{'H'=0x1c00;'ring-hang-l0'=0x2800;'ring-hang-l1'=0x780;'ring-hang-l2'=0x280}
foreach($part in $expected.Keys){if((Get-Item (Join-Path $KdDir "log/$Tag-$part.bin")).Length -ne $expected[$part]){throw "Incomplete capture $part"}}
$extraIndex=0
foreach($extra in $extraGuarded){
 $extraIndex++
 $extraResult=Invoke-KdSend -KdDir $KdDir -Command $extra -AllowDanger -TimeoutSeconds 5 -LockWaitSeconds 1
 $extraResult | ConvertTo-Json -Depth 8
 $extraBytes=[Text.UTF8Encoding]::new($false).GetBytes(($extraResult | ConvertTo-Json -Depth 8))
 $extraPath=Join-Path $KdDir "log/$Tag-hfi-supplement-$extraIndex-send.json"
 $extraFile=[IO.File]::Open($extraPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$extraFile.Write($extraBytes,0,$extraBytes.Length)}finally{$extraFile.Dispose()}
 if($extraResult.ExitCode -ne 0 -or $extraResult.BootId -ne $state.BootId -or $extraResult.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[HFI-SUPPLEMENT-END\]\s*$'){throw 'HFI supplement unresolved/source stop changed; HOLD'}
}
$queueParts=@('hfi-q118','hfi-q120obj','hfi-qdata')
$queueFound=@($queueParts | Where-Object {Test-Path (Join-Path $KdDir "log/$Tag-$_.bin")})
if($queueFound.Count -ne 0 -and $queueFound.Count -ne 3){throw 'Partial HFI queue persistence; HOLD'}
foreach($part in @{'gpuring'=0x10000;'mmu-readback'=0x18;'memstore-rptr'=0x1c;'ring-state'=0x10;'hfi-q118'=0x90;'hfi-q120obj'=0x100;'hfi-qdata'=0x3000;'gmu-log'=0x4000}.GetEnumerator()) {
 $path=Join-Path $KdDir "log/$Tag-$($part.Key).bin"
 if(Test-Path $path){if((Get-Item $path).Length -ne $part.Value){throw "Wrong optional capture size $($part.Key)"}}
 else{"OPTIONAL_UNAVAILABLE $($part.Key); see capture output"}
}
'CAPTURE_OK_HANG_HOST_RAM_ONLY'
