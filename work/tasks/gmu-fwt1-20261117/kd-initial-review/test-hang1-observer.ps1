$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$fixture=Join-Path $PSScriptRoot 'hang1-fixture'
New-Item -ItemType Directory -Force $fixture | Out-Null
$observer=Get-Content (Join-Path $task 'observe-hang1.ps1') -Raw
$observer=$observer.Replace(". (Join-Path `$PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')", ". (Join-Path `$PSScriptRoot 'mock-lib.ps1')")
Set-Content (Join-Path $fixture 'observer.ps1') $observer -Encoding utf8
Copy-Item (Join-Path $task 'preset-hang1.kd') $fixture
$hash=(Get-FileHash (Join-Path $fixture 'preset-hang1.kd') -Algorithm SHA1).Hash
@{Outcome='ready_no_go';Rejected=0;Accepted=30;BootId=1;PresetSha1=$hash}|ConvertTo-Json|Set-Content (Join-Path $fixture 'prep-report.json')
$mock=@'
function Get-KdStatus { param($Root); return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=1} }
function Get-KdLogPos {param($Root);return '1:0:1'}
function Read-KdLogFrom {param($Root,$Token);$marker=if($env:HANG1_TEST_CASE -eq 'SMMU'){'SMMU-FLT-STOP'}else{'HANG-EARLY-STOP'};return @{Rotated=$false;Text="kd> kd> [$marker]`r`n";Token='1:100:1'} }
function Invoke-KdSend {
 param($KdDir,[switch]$Continue,[switch]$Force,$Command,$TimeoutSeconds)
 if($Force){throw 'No forced command permitted in normal path'}
 $kind=if($Continue){'g'}else{$Command}
 $kind|Add-Content (Join-Path $KdDir 'calls.txt')
 return [pscustomobject]@{ExitCode=$(if($Continue){3}else{0});BootId=1}
}
'@
Set-Content (Join-Path $fixture 'mock-lib.ps1') $mock -Encoding ascii
$capture=@'
param([ValidateSet('HANG','SMMU')]$Event,$Tag,$KdDir)
"capture:$Event"|Add-Content (Join-Path $KdDir 'calls.txt')
if($env:HANG1_TEST_CASE -eq 'FAIL'){throw 'Simulated capture failure'}
'@
Set-Content (Join-Path $fixture 'capture-hang1.ps1') $capture -Encoding ascii
foreach($case in @('HANG','SMMU','FAIL')) {
 $callsPath=Join-Path $fixture 'calls.txt'
 if(Test-Path $callsPath){[IO.File]::Delete($callsPath)}
 $env:HANG1_TEST_CASE=$case
 $old=$ErrorActionPreference
 try {
  $ErrorActionPreference='Continue'
  $out=& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $fixture 'observer.ps1') -Tag offline -Seconds 15 -KdDir $fixture 2>&1
  $code=$LASTEXITCODE
 } finally {$ErrorActionPreference=$old}
 $calls=@(Get-Content $callsPath)
 $expected=if($case -eq 'FAIL'){@('g','capture:HANG')}else{@('g',"capture:$case",'bc 12; bc 15','g')}
 if(($calls -join '|') -ne ($expected -join '|') -or ($case -eq 'FAIL' -and $code -eq 0) -or ($case -ne 'FAIL' -and $code -ne 0)){throw "FAIL $case exit=$code calls=$calls output=$out"}
 "PASS $case exit=$code calls=$($calls -join '|')"
}
Remove-Item Env:HANG1_TEST_CASE
'PASS 3 isolated observer integration cases; no live paths/processes touched'
