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
