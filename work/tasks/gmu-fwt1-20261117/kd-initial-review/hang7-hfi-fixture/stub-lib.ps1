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
