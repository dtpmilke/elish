$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$observer=Join-Path $task 'observe-early1.ps1'
$capture=Join-Path $task 'capture-early1.ps1'
$markerLine=(Select-String -LiteralPath $observer -Pattern '^\$marker =').Line
$marker=[regex]::Match($markerLine,"'([^']+)'").Groups[1].Value
$endLine=(Select-String -LiteralPath $capture -Pattern '\$result.Output -notmatch').Line
$endMarker=[regex]::Match($endLine,"'([^']+)'").Groups[1].Value
if(-not $marker -or -not $endMarker){throw 'Missing current marker patterns'}
$cases=@()
foreach($prefix in @('', '0: kd> ', 'kd> ', 'kd> kd> ', '0: kd> kd> 7: kd> ')) {
 foreach($event in @('HFI-EARLY-STOP','SMMU-FLT-STOP')) {
  $cases+=@{Pattern=$marker;Text="$prefix[$event]`r`n";Expected=$true}
 }
 $cases+=@{Pattern=$endMarker;Text="${prefix}[FWT3-CAPTURE-END]`r`n";Expected=$true}
}
foreach($text in @('>>> .echo [HFI-EARLY-STOP]','noise [HFI-EARLY-STOP]','[HFI-EARLY-STOP] extra')) {
 $cases+=@{Pattern=$marker;Text=$text;Expected=$false}
}
foreach($case in $cases) {
 if([regex]::IsMatch($case.Text,$case.Pattern) -ne $case.Expected){throw "Marker mismatch: $($case.Text)"}
}
$priorPreference=$ErrorActionPreference
try {
 $ErrorActionPreference='Continue'
 $out=& powershell -NoProfile -ExecutionPolicy Bypass -File $observer -Tag offline-review -InitialAckFile unused.json -KdDir (Join-Path $PSScriptRoot 'does-not-exist') 2>&1
 $manualExit=$LASTEXITCODE
} finally {$ErrorActionPreference=$priorPreference}
if($manualExit -eq 0 -or ($out -join "`n") -notmatch 'EARLY1 requires normal ready_no_go proof'){throw 'Manual path was not rejected before state access'}
"PASS $($cases.Count) marker cases; manual path refuses before state access"
