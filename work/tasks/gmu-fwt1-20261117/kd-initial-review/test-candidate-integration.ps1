$ErrorActionPreference='Stop'
$fixture=Join-Path $PSScriptRoot 'fixture'
New-Item -ItemType Directory -Force $fixture | Out-Null
$candidate=Get-Content (Join-Path $PSScriptRoot 'kd-prep-boot.candidate.ps1') -Raw
$candidate=$candidate.Replace("`$ToolRoot = [IO.Path]::GetFullPath((Join-Path `$PSScriptRoot '../../../../tools/kd-v3'))", '`$ToolRoot = `$PSScriptRoot'.Replace('`$','$'))
Set-Content (Join-Path $fixture 'prep.ps1') $candidate -Encoding ascii
Copy-Item (Join-Path $PSScriptRoot 'initial-stop-proof.ps1') $fixture
Set-Content (Join-Path $fixture 'preset.kd') '.echo PRESET' -Encoding ascii
$mock=@'
$script:Phase='initial'
$script:State='connected'
function Resolve-KdRoot { param($Root); return $Root }
function Write-KdJsonAtomic { param($Path,$Value); $Value | ConvertTo-Json -Depth 12 | Set-Content $Path }
function Test-KdCommandLine { param($Line,[switch]$Normalize); return @{ Ok=$true; Command=$Line } }
function Test-KdWrapperMutex { param($Root); return $false }
function Get-KdStatus {
 param($Root)
 $state=if($script:Phase -eq 'initial'){'no_debuggee'}else{$script:State}
 $verdict='ok';$alive=$true;$boot=1
 if($script:Phase -eq 'initial') {
   switch($env:KD_INITIAL_TEST_CASE) {
    'live' {$state='running'}
    'fatal' {$state='target_fatal'}
    'stale' {$verdict='status_stale';$alive=$false}
   }
 } else {
   if($env:KD_INITIAL_TEST_CASE -eq 'wrongboot'){$boot=2}
   if($env:KD_INITIAL_TEST_CASE -eq 'goodbreak'){$state='break'}
 }
 return [pscustomobject]@{Verdict=$verdict;Alive=$alive;KdAlive=$true;BootId=$boot;WrapperPid=100;KdPid=200;EffectiveState=$state;State=$state;Raw=[pscustomobject]@{WrapperStartTicks=123456}}
}
function Get-KdLogPos { param($Root); return '1:20:300' }
function Wait-KdLog { param($Root,$Pattern,$Token,$TimeoutSeconds); $script:Phase='stop';return @{Found=$true;StartToken=$Token;Match='nt!DebugService2'} }
function Read-KdLogFrom {
 param($Root,$Token)
 $text=if($env:KD_INITIAL_TEST_CASE -eq 'goodcrlf'){"Kernel Debugger connection established.`r`nnt!DebugService2+0x8:`r`n"}else{"Kernel Debugger connection established`nnt!DebugService2+0x8:`n"}
 return @{Rotated=$false;Text=$text}
}
function Invoke-KdSend {
 param($KdDir,$Command,[switch]$Force,$TimeoutSeconds,$LockWaitSeconds,[switch]$Continue)
 if($Continue){throw 'NoGo violated'}
 [pscustomobject]@{Command=$Command;Force=$Force.IsPresent} | ConvertTo-Json -Compress | Add-Content (Join-Path $KdDir 'calls.jsonl')
 $script:State='break'
 $output=if($Command.StartsWith('.echo ')){$Command.Substring(6)}else{'bl result'}
 if($env:KD_INITIAL_TEST_CASE -eq 'goodrepeat' -and $Command.StartsWith('.echo __KD_INITIAL_STOP_')){$output="kd> kd> $output"}
 $boot=if($env:KD_INITIAL_TEST_CASE -eq 'preset_wrongboot' -and $Command -eq '.echo PRESET'){2}else{1}
 return [pscustomobject]@{ExitCode=0;Consumed=$true;Ack='ack';BootId=$boot;Output=$output;Errors=@();State='acknowledged'}
}
'@
Set-Content (Join-Path $fixture 'kdv3-lib.ps1') $mock -Encoding ascii
$cases=@(
 @{Name='goodconnected';Code=0;Calls=3;Forced=1;Accepted=1},
 @{Name='goodcrlf';Code=0;Calls=3;Forced=1;Accepted=1},
 @{Name='goodrepeat';Code=0;Calls=3;Forced=1;Accepted=1},
 @{Name='goodbreak';Code=0;Calls=2;Forced=0;Accepted=1},
 @{Name='live';Code=30;Calls=0;Forced=0;Accepted=0},
 @{Name='fatal';Code=30;Calls=0;Forced=0;Accepted=0},
 @{Name='stale';Code=37;Calls=0;Forced=0;Accepted=0},
 @{Name='wrongboot';Code=33;Calls=0;Forced=0;Accepted=0},
 @{Name='preset_wrongboot';Code=34;Calls=2;Forced=1;Accepted=0}
)
foreach($case in $cases) {
 $dir=Join-Path $fixture $case.Name
 New-Item -ItemType Directory -Force $dir | Out-Null
 $callsPath=Join-Path $dir 'calls.jsonl'
 if([IO.File]::Exists($callsPath)){[IO.File]::Delete($callsPath)}
 $env:KD_INITIAL_TEST_CASE=$case.Name
 $out=& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $fixture 'prep.ps1') -KdDir $dir -Preset (Join-Path $fixture 'preset.kd') -NoGo 2>&1
 $exit=$LASTEXITCODE
 $calls=@();if(Test-Path $callsPath){$calls=@(Get-Content $callsPath | ForEach-Object{$_|ConvertFrom-Json})}
 $report=Get-Content (Join-Path $dir 'prep-report.json') -Raw | ConvertFrom-Json
 if($case.Code -notin @(30,37) -and ($report.InitialStopStartToken -ne '1:20:300' -or $report.InitialStopBaseline.BootId -ne 1 -or $report.InitialStopBaseline.Raw.WrapperStartTicks -ne 123456 -or -not $report.InitialStopWait.Found)){throw "Missing retry proof $($case.Name)"}
 if($exit -ne $case.Code -or $calls.Count -ne $case.Calls -or @($calls|Where-Object Force).Count -ne $case.Forced -or $report.Accepted -ne $case.Accepted){throw "FAIL $($case.Name): exit=$exit calls=$($calls.Count) accepted=$($report.Accepted) output=$out"}
 "PASS $($case.Name) exit=$exit calls=$($calls.Count) forced=$(@($calls|Where-Object Force).Count) outcome=$($report.Outcome)"
}
Remove-Item Env:KD_INITIAL_TEST_CASE
"PASS $($cases.Count) isolated candidate integration cases; no live paths/processes touched"
