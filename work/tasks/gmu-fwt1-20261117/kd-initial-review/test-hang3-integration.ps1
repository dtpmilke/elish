$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang3-fixture'
New-Item -ItemType Directory -Force $fixture|Out-Null
$source=Get-Content (Join-Path $task 'capture-hang3.ps1') -Raw
$source=$source.Replace(". (Join-Path `$PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')",". (Join-Path `$PSScriptRoot 'mock-lib.ps1')")
Set-Content (Join-Path $fixture 'capture-hang3.ps1') $source -Encoding ascii
Copy-Item (Join-Path $task 'write_smmu_epoch.py') $fixture
$brokerDir=Join-Path $fixture 'buffer-review/HANG3'
New-Item -ItemType Directory -Force $brokerDir|Out-Null
$mock=@'
function Get-KdStatus {
 param($Root)
 $boot=if((Test-Path (Join-Path $Root 'source-boot-change')) -or (Test-Path (Join-Path $Root 'post-boot-change'))){2}else{1}
 return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=$boot}
}
function Invoke-KdSend {
 param($KdDir,$Command,$TimeoutSeconds,[switch]$Continue,[switch]$Force)
 if($Continue -or $Force){throw 'Capture cannot resume/force'}
 foreach($required in @('@pc == qcdxkm8250+0x3bac','dwo(@x21+0x38) == 0','@$t18 == poi(poi(@x21+0x20)+0x638)')){if(-not $Command.Contains($required)){throw 'Missing same-stop source proof'}}
 $out="kd> kd> [SMMU-EPOCH-STOP-PROOF]`r`npc=fffff80340003bac`r`nx21=ffffc48112345600`r`n`$t18=ffffc48112340000`r`n"
 if($env:HANG3_TEST_CASE -eq 'BADPROOF'){$out='[SMMU-EPOCH-REJECT]'}
 return [pscustomobject]@{ExitCode=0;BootId=1;Output=$out}
}
'@
Set-Content (Join-Path $fixture 'mock-lib.ps1') $mock -Encoding ascii
$producer=@'
param($Tag,$KdDir,[switch]$ValidateOnly)
if($ValidateOnly){return}
New-Item -ItemType Directory -Force (Join-Path $KdDir 'log')|Out-Null
$parts=@{'faultinfo'=0x50;'ring-flt-l0'=0x2800;'ring-flt-l1'=0x780;'ring-flt-l2'=0x280}
if($env:HANG3_TEST_CASE -ne 'COREONLY'){$parts+=@{'H'=0x1c00;'gpuring'=0x10000;'mmu-readback'=0x18;'memstore'=0xc;'ring-state'=0x10}}
foreach($p in $parts.GetEnumerator()){[IO.File]::WriteAllBytes((Join-Path $KdDir "log/$Tag-$($p.Key).bin"),(New-Object byte[] $p.Value))}
if($env:HANG3_TEST_CASE -eq 'SOURCECHANGE'){'changed'|Set-Content (Join-Path $KdDir 'source-boot-change')}
'@
Set-Content (Join-Path $fixture 'capture-smmu3.ps1') $producer -Encoding ascii
Set-Content (Join-Path $fixture 'capture-hang2.ps1') 'param($Event,$Tag,$KdDir,[switch]$ValidateOnly);"delegate:$Event"|Set-Content (Join-Path $KdDir "delegated.txt")' -Encoding ascii
$broker=@'
from pathlib import Path
import argparse,os,json
p=argparse.ArgumentParser()
p.add_argument('--kd-dir',type=Path);p.add_argument('--tag');p.add_argument('--boot-id');p.add_argument('--seconds');a=p.parse_args()
(a.kd_dir/'broker-called').write_text('yes')
case=os.environ['HANG3_TEST_CASE']
if case=='POSTBOOT':(a.kd_dir/'post-boot-change').write_text('yes')
if case=='BLOCKED':(a.kd_dir/'blocked-request.json').write_text('{}')
(a.kd_dir/'mock-walk-manifest.json').write_text(json.dumps({'status':'optional_aborted' if case=='OPTIONAL' else 'completed'}))
raise SystemExit(2 if case=='HOLD' else 0)
'@
Set-Content (Join-Path $brokerDir 'capture_ib_ram.py') $broker -Encoding ascii
foreach($case in @('COMPLETE','OPTIONAL','HOLD','POSTBOOT','BLOCKED','HANG','BADPROOF','SOURCECHANGE','COREONLY')){
 $dir=Join-Path $fixture $case
 New-Item -ItemType Directory -Force $dir|Out-Null
 foreach($name in @('broker-called','post-boot-change','source-boot-change','blocked-request.json','delegated.txt')){
  $path=Join-Path $dir $name;if(Test-Path $path){[IO.File]::Delete($path)}
 }
 $epoch=Join-Path $dir "log/$case-capture-epoch.json"
 if(Test-Path $epoch){[IO.File]::Delete($epoch)}
 if($case -eq 'COREONLY') {foreach($part in @('H','gpuring','mmu-readback','memstore')){$path=Join-Path $dir "log/$case-$part.bin";if(Test-Path $path){[IO.File]::Delete($path)}}}
 $env:HANG3_TEST_CASE=$case
 $event=if($case -eq 'HANG'){'HANG'}else{'SMMU'}
 $old=$ErrorActionPreference
 try{
  $ErrorActionPreference='Continue'
  $out=& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $fixture 'capture-hang3.ps1') -Event $event -Tag $case -KdDir $dir 2>&1
  $code=$LASTEXITCODE
 }finally{$ErrorActionPreference=$old}
 $ok=$case -in @('COMPLETE','OPTIONAL','HANG','COREONLY')
 if(($code -eq 0) -ne $ok){throw "FAIL $case exit=$code output=$out"}
 $dispatched=$case -in @('COMPLETE','OPTIONAL','HOLD','POSTBOOT','BLOCKED')
 if((Test-Path (Join-Path $dir 'broker-called')) -ne $dispatched){throw "Wrong broker dispatch $case"}
 if($dispatched){
  $e=Get-Content $epoch -Raw|ConvertFrom-Json
  if($e.StopKind -ne 'SMMU' -or $e.ContextAddress -ne '0xffffc48112345600' -or $e.HAddress -ne '0xffffc48112340000' -or $e.ModuleBase -ne '0xfffff80340000000' -or $e.BootId -ne 1 -or @($e.sha256.psobject.Properties).Count -ne 5){throw "Bad exact epoch $case"}
 }
 if($case -eq 'HANG' -and (Get-Content (Join-Path $dir 'delegated.txt')) -ne 'delegate:HANG'){throw 'HANG not delegated unchanged'}
 if($case -eq 'COREONLY' -and (Test-Path $epoch)){throw 'Core-only must not create epoch'}
 "PASS $case exit=$code broker=$dispatched"
}
Remove-Item Env:HANG3_TEST_CASE
'PASS 9 workspace-only wrapper tests; actual epoch writer; no KD/device access'
