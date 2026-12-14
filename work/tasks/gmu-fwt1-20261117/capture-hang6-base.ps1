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
if($ValidateOnly){"VALIDATED HANG $($command.Length) characters";return}
$state=Get-KdStatus $KdDir
if(-not $state.Alive -or $state.EffectiveState -ne 'break' -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'Need confirmed stop without pending request'}
if(Get-ChildItem (Join-Path $KdDir 'log') -Filter "$Tag-*.bin"){throw 'Capture tag already used'}
$result=Invoke-KdSend -KdDir $KdDir -Command $command -AllowDanger -TimeoutSeconds 25
$result|ConvertTo-Json -Depth 8
if($result.ExitCode -ne 0 -or $result.BootId -ne $state.BootId -or $result.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[HANG-CAPTURE-END\]\s*$'){throw 'HANG capture not confirmed'}
$expected=@{'H'=0x1c00;'ring-hang-l0'=0x2800;'ring-hang-l1'=0x780;'ring-hang-l2'=0x280}
foreach($part in $expected.Keys){if((Get-Item (Join-Path $KdDir "log/$Tag-$part.bin")).Length -ne $expected[$part]){throw "Incomplete capture $part"}}
foreach($part in @{'gpuring'=0x10000;'mmu-readback'=0x18;'memstore-rptr'=0x1c;'ring-state'=0x10}.GetEnumerator()) {
 $path=Join-Path $KdDir "log/$Tag-$($part.Key).bin"
 if(Test-Path $path){if((Get-Item $path).Length -ne $part.Value){throw "Wrong optional capture size $($part.Key)"}}
 else{"OPTIONAL_UNAVAILABLE $($part.Key); see capture output"}
}
'CAPTURE_OK_HANG_HOST_RAM_ONLY'
