$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang7-observer-fixture'
New-Item -ItemType Directory -Force $fixture|Out-Null
$observer=Get-Content (Join-Path $task 'observe-hang7.ps1') -Raw
$original=". (Join-Path `$PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')"
if(-not $observer.Contains($original)){throw 'Cannot isolate observer library'}
$observer=$observer.Replace($original,". (Join-Path `$PSScriptRoot 'mock-lib.ps1')")
Set-Content (Join-Path $fixture 'observer.ps1') $observer -Encoding UTF8
Copy-Item (Join-Path $task 'preset-hang1.kd') $fixture
$hash=(Get-FileHash (Join-Path $fixture 'preset-hang1.kd') -Algorithm SHA1).Hash
@{Outcome='ready_no_go';Rejected=0;Accepted=30;BootId=1;PresetSha1=$hash}|ConvertTo-Json|Set-Content (Join-Path $fixture 'prep-report.json')
$mock=@'
function Get-KdStatus {param($Root);return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=1}}
function Get-KdLogPos {param($Root);return '1:0:1'}
function Read-KdLogFrom {param($Root,$Token);$marker=if($env:H7_OBSERVER_CASE -eq 'SMMU'){'SMMU-FLT-STOP'}else{'HANG-EARLY-STOP'};return @{Rotated=$false;Text="kd> kd> [$marker]`r`n";Token='1:100:1'}}
function Invoke-KdSend {param($KdDir,[switch]$Continue,[switch]$Force,$Command,$TimeoutSeconds);if($Force){throw 'Force forbidden'};$kind=if($Continue){'g'}else{$Command};Add-Content (Join-Path $KdDir 'calls.txt') $kind;return [pscustomobject]@{ExitCode=$(if($Continue){3}else{0});BootId=1}}
function powershell.exe {
 param([switch]$NoProfile,$ExecutionPolicy,$File,$Mode,$Tag,$KdDir)
 if($Mode -ne 'Install' -or $File -notlike '*driver-cp-snapshot.ps1'){throw 'Unexpected process invocation'}
 Add-Content (Join-Path $KdDir 'calls.txt') 'install:CP'
 $global:LASTEXITCODE=if($env:H7_OBSERVER_CASE -eq 'INSTALLFAIL'){2}else{0}
}
'@
Set-Content (Join-Path $fixture 'mock-lib.ps1') $mock -Encoding ASCII
$capture=@'
param($Event,$Tag,$KdDir)
Add-Content (Join-Path $KdDir 'calls.txt') "capture:$Event"
if($env:H7_OBSERVER_CASE -eq 'CAPTUREFAIL'){throw 'Mock capture failure'}
'@
Set-Content (Join-Path $fixture 'capture-hang7.ps1') $capture -Encoding ASCII
foreach($case in @('HANG','SMMU','INSTALLFAIL','CAPTUREFAIL')){
 $callsPath=Join-Path $fixture 'calls.txt';if(Test-Path $callsPath){[IO.File]::Delete($callsPath)}
 $env:H7_OBSERVER_CASE=$case;$old=$ErrorActionPreference
 try{$ErrorActionPreference='Continue';$out=& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $fixture 'observer.ps1') -Tag offline -Seconds 15 -KdDir $fixture 2>&1;$code=$LASTEXITCODE}finally{$ErrorActionPreference=$old}
 $calls=@(Get-Content $callsPath)
 $expected=switch($case){'HANG'{@('g','capture:HANG','install:CP','bc 12; bc 15','g')};'SMMU'{@('g','capture:SMMU','bc 12; bc 15','g')};'INSTALLFAIL'{@('g','capture:HANG','install:CP')};'CAPTUREFAIL'{@('g','capture:HANG')}}
 if(($calls -join '|') -ne ($expected -join '|') -or (($code -eq 0) -ne ($case -in @('HANG','SMMU')))){throw "FAIL $case exit=$code calls=$calls output=$out"}
 "PASS $case exit=$code calls=$($calls -join '|')"
}
Remove-Item Env:H7_OBSERVER_CASE
'PASS 4 isolated observer cases; mocked sender and CP process, no device access'
