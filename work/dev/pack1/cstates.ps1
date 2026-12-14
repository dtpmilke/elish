$ErrorActionPreference = 'Continue'
$names = '\Processor Information(_Total)\% C1 Time','\Processor Information(_Total)\% C2 Time','\Processor Information(_Total)\% C3 Time','\Processor Information(_Total)\% Idle Time','\Processor Information(_Total)\% Processor Time'
$c = Get-Counter -Counter $names -SampleInterval 2 -MaxSamples 5 -ErrorAction SilentlyContinue
if ($c) { $c | ForEach-Object { ($_.CounterSamples | ForEach-Object { '{0}={1:N1}' -f (($_.Path -split '\')[-1]), $_.CookedValue }) -join '  ' } } else { 'счётчики недоступны' }
'--- per-cpu C3:'
(Get-Counter '\Processor Information(*)\% C3 Time' -ErrorAction SilentlyContinue).CounterSamples | ForEach-Object { '{0}={1:N1}' -f ($_.InstanceName), $_.CookedValue }
'--- idle states (powercfg /energy skip); power-related events:'
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Processor-Power'; StartTime=(Get-Date).AddMinutes(-30)} -MaxEvents 3 -ErrorAction SilentlyContinue | ForEach-Object { $_.Id }
