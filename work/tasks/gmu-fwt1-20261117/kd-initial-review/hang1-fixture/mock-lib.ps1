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
