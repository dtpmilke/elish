$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang7-hfi-fixture'
New-Item -ItemType Directory -Force $fixture|Out-Null
$source=Get-Content (Join-Path $task 'capture-hang7-base.ps1') -Raw
$line=@($source -split "`r?`n"|Where-Object {$_ -like "*'../../../tools/kd-v3/kdv3-lib.ps1'*"})
if($line.Count -ne 1){throw 'Cannot isolate producer library exactly'}
$source=$source.Replace($line[0],". (Join-Path `$PSScriptRoot 'stub-lib.ps1')")
if($source -match 'tools/kd-v3/kdv3-lib'){throw 'Real library reference survived'}
Set-Content (Join-Path $fixture 'capture.ps1') $source -Encoding UTF8
$stub=@'
$script:Calls=0
function Get-KdStatus {param($Root) return [pscustomobject]@{Alive=$true;Verdict='ok';EffectiveState='break';BootId=7}}
function Test-KdCommandLine {param($Line,[switch]$AllowDanger) return [pscustomobject]@{Ok=$true;Errors=@()}}
function Invoke-KdSend {
 param($KdDir,$Command,[switch]$AllowDanger,$TimeoutSeconds,$LockWaitSeconds)
 $script:Calls++
 if($script:Calls -gt 1 -and ($TimeoutSeconds -ne 5 -or $LockWaitSeconds -ne 1)){throw 'Supplement wait budget differs from accepted contract'}
 Add-Content (Join-Path $KdDir 'calls.txt') "$script:Calls length=$($Command.Length) timeout=$TimeoutSeconds lock=$LockWaitSeconds"
 if($Command.Length -gt 3900){throw 'Oversize command sent'}
 $case=$env:HFI_FIXTURE_CASE
 foreach($m in [regex]::Matches($Command,'\.writemem\s+(\S+)\s+[^;{}]*?L\?0x([0-9a-f]+)')){
  $path=$m.Groups[1].Value;$n=[Convert]::ToInt32($m.Groups[2].Value,16)
  if($case -eq 'absent' -and [IO.Path]::GetFileName($path) -match '-(hfi-|gmu-log)'){continue}
  if($case -eq 'missing-queue' -and [IO.Path]::GetFileName($path) -match 'hfi-qdata'){continue}
  if($case -eq 'partial' -and [IO.Path]::GetFileName($path) -match 'hfi-qdata'){$n--}
  [IO.File]::WriteAllBytes($path,(New-Object byte[] $n))
 }
 $out=if($script:Calls -eq 1){'0: kd> kd> [HANG-CAPTURE-END]'}else{'kd> kd> [HFI-SUPPLEMENT-END]'}
 $boot=7;$exit=0
 if($script:Calls -eq 2){
  if($case -eq 'stale'){$boot=8}
  if($case -eq 'missing-end'){$out='[OTHER-END]'}
  if($case -eq 'pending'){$exit=9;$out=''}
 }
 return [pscustomobject]@{ExitCode=$exit;BootId=$boot;State='acknowledged';Consumed=($exit -eq 0);TargetState='break';Ack='__MOCK_ACK__';Output=$out}
}
'@
Set-Content (Join-Path $fixture 'stub-lib.ps1') $stub -Encoding UTF8
foreach($case in @('all','absent','partial','stale','missing-end','pending','missing-queue','json-fail')){
 $dir=Join-Path $fixture ($case+'-'+[guid]::NewGuid().ToString('N'))
 New-Item -ItemType Directory -Force (Join-Path $dir 'log')|Out-Null
 if($case -eq 'json-fail'){Set-Content (Join-Path $dir 'log/fixture-hfi-supplement-1-send.json') 'KEEP'}
 $env:HFI_FIXTURE_CASE=$case
 $old=$ErrorActionPreference
 try{$ErrorActionPreference='Continue';$out=& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $fixture 'capture.ps1') -Event HANG -Tag fixture -KdDir $dir 2>&1;$code=$LASTEXITCODE}finally{$ErrorActionPreference=$old}
 $expected=$case -in @('all','absent')
 if(($code -eq 0) -ne $expected){throw "FAIL $case code=$code output=$out"}
 $calls=@(Get-Content (Join-Path $dir 'calls.txt'))
 $expectedCalls=if($case -in @('stale','missing-end','pending','json-fail')){2}else{3}
 if($calls.Count -ne $expectedCalls){throw "FAIL $case calls=$($calls.Count)"}
 if(-not(Test-Path (Join-Path $dir 'log/fixture-H.bin'))){throw 'Core evidence lost'}
 if($case -eq 'json-fail' -and (Get-Content (Join-Path $dir 'log/fixture-hfi-supplement-1-send.json') -Raw).Trim() -ne 'KEEP'){throw 'Existing JSON overwritten'}
 if($case -ne 'json-fail' -and -not(Test-Path (Join-Path $dir 'log/fixture-hfi-supplement-1-send.json'))){throw 'Sender JSON not retained'}
 if($case -eq 'absent' -and @($out|Where-Object {$_ -like 'OPTIONAL_UNAVAILABLE hfi-*' -or $_ -like 'OPTIONAL_UNAVAILABLE gmu-log*'}).Count -ne 4){throw 'Absent HFI components not explicitly labeled'}
 "PASS $case calls=$($calls.Count) exit=$code"
}
Remove-Item Env:HFI_FIXTURE_CASE
'PASS 8 real-producer mock cases; inert library only, no KD/device access'
