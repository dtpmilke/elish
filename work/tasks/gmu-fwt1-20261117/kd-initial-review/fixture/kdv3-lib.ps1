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
