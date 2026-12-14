$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang2-fixture'
New-Item -ItemType Directory -Force $fixture | Out-Null
$source=Get-Content (Join-Path $task 'capture-hang2.ps1') -Raw
$source=$source.Replace(". (Join-Path `$PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')",". (Join-Path `$PSScriptRoot 'mock-lib.ps1')")
Set-Content (Join-Path $fixture 'capture-hang2.ps1') $source -Encoding ascii
Copy-Item (Join-Path $task 'write_capture_epoch.py') $fixture
$brokerDir=Join-Path $fixture 'buffer-review/HANG2'
New-Item -ItemType Directory -Force $brokerDir | Out-Null
$mock=@'
function Get-KdStatus {
 param($Root)
 $boot=if((Test-Path (Join-Path $Root 'post-boot-change')) -or (Test-Path (Join-Path $Root 'source-boot-change'))){2}else{1}
 return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=$boot}
}
function Invoke-KdSend {
 param($KdDir,$Command,$TimeoutSeconds,[switch]$Continue,[switch]$Force)
 if($Continue -or $Force){throw 'No continue/force allowed in capture wrapper'}
 if($Command -notmatch 'EPOCH-STOP-PROOF' -or $Command -notmatch '@pc == qcdxkm8250\+0x1b798' -or $Command -notmatch '@x20 == @\$t18'){throw 'Epoch proof guards absent'}
 'proof'|Add-Content (Join-Path $KdDir 'calls.txt')
 $text="kd> kd> [EPOCH-STOP-PROOF]`r`npc=fffff8034001b798`r`nx20=ffffc48112340000`r`n"
 if($env:HANG2_TEST_CASE -eq 'BADPROOF'){$text='[EPOCH-WRONG-PC]'}
 return [pscustomobject]@{ExitCode=0;BootId=1;Output=$text}
}
'@
Set-Content (Join-Path $fixture 'mock-lib.ps1') $mock -Encoding ascii
$old=@'
param($Event,$Tag,$KdDir,[switch]$ValidateOnly)
"capture:$Event"|Add-Content (Join-Path $KdDir 'calls.txt')
if($ValidateOnly -or $Event -ne 'HANG'){return}
New-Item -ItemType Directory -Force (Join-Path $KdDir 'log')|Out-Null
foreach($pair in @{'H'=0x1c00;'gpuring'=0x10000;'mmu-readback'=0x18}.GetEnumerator()){
 [IO.File]::WriteAllBytes((Join-Path $KdDir "log/$Tag-$($pair.Key).bin"),(New-Object byte[] $pair.Value))
}
if($env:HANG2_TEST_CASE -eq 'SOURCECHANGE'){'changed'|Set-Content (Join-Path $KdDir 'source-boot-change')}
'@
Set-Content (Join-Path $fixture 'capture-hang1.ps1') $old -Encoding ascii
$broker=@'
from pathlib import Path
import argparse,os,json
p=argparse.ArgumentParser()
p.add_argument('--kd-dir',type=Path);p.add_argument('--tag');p.add_argument('--boot-id');p.add_argument('--seconds');a=p.parse_args()
(a.kd_dir/'broker-called').write_text('yes')
case=os.environ['HANG2_TEST_CASE']
if case=='POSTBOOT':(a.kd_dir/'post-boot-change').write_text('changed')
if case=='BLOCKED':(a.kd_dir/'blocked-request.json').write_text('{}')
(a.kd_dir/'mock-walk-manifest.json').write_text(json.dumps({'status':'optional_aborted' if case=='OPTIONAL' else 'completed'}))
raise SystemExit(2 if case=='HOLD' else 0)
'@
Set-Content (Join-Path $brokerDir 'capture_ib_ram.py') $broker -Encoding ascii
foreach($case in @('COMPLETE','OPTIONAL','HOLD','POSTBOOT','BLOCKED','SMMU','BADPROOF','SOURCECHANGE')){
 $dir=Join-Path $fixture $case
 New-Item -ItemType Directory -Force $dir|Out-Null
 # Reruns only delete this test's own fixture files.
 foreach($name in @('calls.txt','broker-called','post-boot-change','source-boot-change','blocked-request.json')){
  $path=Join-Path $dir $name
  if(Test-Path $path){[IO.File]::Delete($path)}
 }
 $epoch=Join-Path $dir "log/$case-capture-epoch.json"
 if(Test-Path $epoch){[IO.File]::Delete($epoch)}
 $env:HANG2_TEST_CASE=$case
 $event=if($case -eq 'SMMU'){'SMMU'}else{'HANG'}
 $oldPref=$ErrorActionPreference
 try{
  $ErrorActionPreference='Continue'
  $out=& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $fixture 'capture-hang2.ps1') -Event $event -Tag $case -KdDir $dir 2>&1
  $code=$LASTEXITCODE
 }finally{$ErrorActionPreference=$oldPref}
 $ok=$case -in @('COMPLETE','OPTIONAL','SMMU')
 if(($code -eq 0) -ne $ok){throw "FAIL $case exit=$code output=$out"}
 $brokerExpected=$case -in @('COMPLETE','OPTIONAL','HOLD','POSTBOOT','BLOCKED')
 if((Test-Path (Join-Path $dir 'broker-called')) -ne $brokerExpected){throw "Wrong broker dispatch $case"}
 if($brokerExpected){
  $json=Get-Content $epoch -Raw|ConvertFrom-Json
  if($json.ModuleBase -ne '0xfffff80340000000' -or $json.HAddress -ne '0xffffc48112340000' -or $json.StopPC -ne '0xfffff8034001b798' -or $json.BootId -ne 1 -or $json.tag -ne $case){throw "Wrong exact epoch $case"}
 }
 "PASS $case exit=$code broker=$brokerExpected"
}
Remove-Item Env:HANG2_TEST_CASE
'PASS 8 workspace-only integration cases with actual epoch writer; no KD/device calls'
