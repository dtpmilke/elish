$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang8-observer-fixture'
New-Item -ItemType Directory -Force (Join-Path $fixture 'log')|Out-Null
$observer=Get-Content (Join-Path $task 'observe-hang8.ps1') -Raw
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
function Read-KdLogFrom {param($Root,$Token);$marker=if($env:H8_OBSERVER_CASE -like 'SMMU*'){'SMMU-FLT-STOP'}else{'HANG-EARLY-STOP'};return @{Rotated=$false;Text="kd> kd> [$marker]`r`n";Token='1:100:1'}}
function Invoke-KdSend {param($KdDir,[switch]$Continue,[switch]$Force,$Command,$TimeoutSeconds);if($Force){throw 'Force forbidden'};$kind=if($Continue){'g'}else{$Command};Add-Content (Join-Path $KdDir 'calls.txt') $kind;return [pscustomobject]@{ExitCode=$(if($Continue){3}else{0});BootId=1}}
function powershell.exe {
 param([switch]$NoProfile,$ExecutionPolicy,$File,$Mode,$Tag,$KdDir,$SourceKind)
 if($Mode -ne 'Install' -or $File -notlike '*driver-cp-snapshot8.ps1' -or $SourceKind -notin @('HANG','SMMU')){throw 'Unexpected process invocation'}
 Add-Content (Join-Path $KdDir 'calls.txt') "install:CP:$SourceKind"
 $global:LASTEXITCODE=if($env:H8_OBSERVER_CASE -like '*INSTALLFAIL'){2}else{0}
}
'@
Set-Content (Join-Path $fixture 'mock-lib.ps1') $mock -Encoding ASCII
$capture=@'
param($Event,$Tag,$KdDir)
Add-Content (Join-Path $KdDir 'calls.txt') "capture:$Event"
if($env:H8_OBSERVER_CASE -eq 'CAPTUREFAIL'){throw 'Mock capture failure'}
if($env:H8_OBSERVER_CASE -ne 'SMMUCORE'){Set-Content (Join-Path $KdDir "log/$Tag-capture-epoch.json") '{}'}
'@
Set-Content (Join-Path $fixture 'capture-hang8.ps1') $capture -Encoding ASCII
foreach($case in @('HANG','SMMU','SMMUCORE','INSTALLFAIL','CAPTUREFAIL','SMMUINSTALLFAIL')){
 $callsPath=Join-Path $fixture 'calls.txt';if(Test-Path $callsPath){[IO.File]::Delete($callsPath)}
 $ep=Join-Path $fixture 'log/offline-capture-epoch.json';if(Test-Path $ep){[IO.File]::Delete($ep)}
 $env:H8_OBSERVER_CASE=$case;$old=$ErrorActionPreference
 try{$ErrorActionPreference='Continue';$out=& powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $fixture 'observer.ps1') -Tag offline -Seconds 15 -KdDir $fixture 2>&1;$code=$LASTEXITCODE}finally{$ErrorActionPreference=$old}
 $calls=@(Get-Content $callsPath)
 $expected=switch($case){'HANG'{@('g','capture:HANG','install:CP:HANG','bc 12; bc 15','g')};'SMMU'{@('g','capture:SMMU','install:CP:SMMU','bc 12; bc 15','g')};'SMMUCORE'{@('g','capture:SMMU','bc 12; bc 15','g')};'INSTALLFAIL'{@('g','capture:HANG','install:CP:HANG')};'CAPTUREFAIL'{@('g','capture:HANG')};'SMMUINSTALLFAIL'{@('g','capture:SMMU','install:CP:SMMU')}}
 if(($calls -join '|') -ne ($expected -join '|') -or (($code -eq 0) -ne ($case -in @('HANG','SMMU','SMMUCORE')))){throw "FAIL $case exit=$code calls=$calls output=$out"}
 if($case -eq 'SMMUCORE' -and ($out -join "`n") -notmatch 'DRIVER_CP_UNAVAILABLE_NO_SOURCE_EPOCH'){throw 'Missing explicit no-epoch outcome'}
 "PASS $case exit=$code calls=$($calls -join '|')"
}
Remove-Item Env:H8_OBSERVER_CASE
'PASS 6 isolated observer cases; mocked sender/CP process, no KD/device access'
