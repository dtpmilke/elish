param([Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,39}$')][string]$Tag,[string]$KdDir='C:\kd',[switch]$ValidateOnly)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$base=$KdDir.Replace('\','/')+'/log/'+$Tag+'-'
$core=@('.echo [SMMU-CONTEXT-CAPTURE]','r pc','r sp','r x21','r x19','r w10',
 ('.writemem '+$base+'faultinfo.bin @sp+0x20 L?0x50'),
 ('.writemem '+$base+'ring-flt-l0.bin poi(qcdxkm8250+0x1c6b80) L?0x2800'),
 ('.writemem '+$base+'ring-flt-l1.bin poi(qcdxkm8250+0x1c6c18) L?0x780'),
 ('.writemem '+$base+'ring-flt-l2.bin poi(qcdxkm8250+0x1c6c58) L?0x280'))
$h='poi(poi(@x21+0x20)+0x638)'
$body=@(('r $t18 = '+$h),'.echo [SMMU-NODE0-H]','r $t18',
 ('.writemem '+$base+'H.bin @$t18 L?0x1c00'),
 ('.if ($vvalid(poi(@$t18+0x1378),0x18)) { .writemem '+$base+'mmu-readback.bin poi(@$t18+0x1378) L?0x18 } .else { .echo [READBACK-UNAVAILABLE] }'),
 ('.if ($vvalid(poi(@$t18+0x12d8),0x10000)) { .writemem '+$base+'gpuring.bin poi(@$t18+0x12d8) L?0x10000 } .else { .echo [GPURING-UNAVAILABLE] }'),
 ('.if ($vvalid(poi(@$t18+0x298),0xc)) { .writemem '+$base+'memstore.bin poi(@$t18+0x298) L?0xc } .else { .echo [MEMSTORE-UNAVAILABLE] }'),
 ('.if ($vvalid(poi(@$t18+0x12c8),0x10)) { .writemem '+$base+'ring-state.bin poi(@$t18+0x12c8) L?0x10 } .else { .echo [RING-STATE-UNAVAILABLE] }'),
 '.echo [MMU-READBACK-MAY-BE-STALE]') -join '; '
$guards=@('$vvalid(@x21,0x3c)','dwo(@x21+0x38) == 0','poi(@x21+0x20) != 0','$vvalid(poi(@x21+0x20),0x640)',
 ($h+' != 0'),('('+$h+' >> 0n48) == 0xffff'),('('+$h+' & 7) == 0'),('$vvalid('+$h+',0x1c00)'),
 ('dwo('+$h+'+0x78) == 0xdeadbeef'),('(dwo('+$h+'+0x7c) & 1) != 0'))
foreach($condition in $guards[($guards.Count-1)..0]){$body='.if ('+$condition+') { '+$body+' } .else { .echo [SMMU-H-UNAVAILABLE] }'}
$command=($core -join '; ')+'; '+$body+'; .echo [SMMU-CONTEXT-CAPTURE-END]'
foreach($condition in @('$vvalid(@sp+0x20,0x50)','@pc == qcdxkm8250+0x3bac')){$command='.if ('+$condition+') { '+$command+' } .else { .echo [SMMU-WRONG-STOP] }'}
$test=Test-KdCommandLine -Line $command -AllowDanger
if(-not $test.Ok){throw ($test.Errors -join ',')}
if($ValidateOnly){"VALIDATED SMMU3 $($command.Length) characters";return}
$state=Get-KdStatus $KdDir
if(-not $state.Alive -or $state.EffectiveState -ne 'break' -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'Need confirmed stop without pending request'}
if(Get-ChildItem (Join-Path $KdDir 'log') -Filter "$Tag-*.bin"){throw 'Capture tag already used'}
$result=Invoke-KdSend -KdDir $KdDir -Command $command -AllowDanger -TimeoutSeconds 25
$result|ConvertTo-Json -Depth 8
if($result.ExitCode -ne 0 -or $result.BootId -ne $state.BootId -or $result.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[SMMU-CONTEXT-CAPTURE-END\]\s*$'){throw 'SMMU core capture failed'}
foreach($part in @{'faultinfo'=0x50;'ring-flt-l0'=0x2800;'ring-flt-l1'=0x780;'ring-flt-l2'=0x280}.GetEnumerator()){
 if((Get-Item (Join-Path $KdDir "log/$Tag-$($part.Key).bin")).Length -ne $part.Value){throw "Incomplete core capture $($part.Key)"}
}
foreach($part in @{'H'=0x1c00;'mmu-readback'=0x18;'gpuring'=0x10000;'memstore'=0xc;'ring-state'=0x10}.GetEnumerator()){
 $path=Join-Path $KdDir "log/$Tag-$($part.Key).bin"
 if(Test-Path $path){if((Get-Item $path).Length -ne $part.Value){throw "Wrong optional size $($part.Key)"}}else{"OPTIONAL_UNAVAILABLE $($part.Key)"}
}
'CAPTURE_OK_SMMU3_CORE; optional node0 context separately gated'
