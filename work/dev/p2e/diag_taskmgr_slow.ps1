'=== 1. NVTBB LOG TAIL ==='
if (Test-Path 'C:\Windows\nvtbb.log') { Get-Content 'C:\Windows\nvtbb.log' -Tail 10 } else { 'no nvtbb.log' }
'=== 2. DISK READ SPEED (UFS) ==='
$sw = [Diagnostics.Stopwatch]::StartNew()
$b = [IO.File]::ReadAllBytes('C:\Windows\System32\taskmgr.exe')
$sw.Stop()
"taskmgr.exe size=$([math]::Round($b.Length/1MB,2))MB read=$($sw.ElapsedMilliseconds)ms"
'=== 3. DEFENDER REALTIME ==='
Get-MpPreference -EA SilentlyContinue | Select-Object DisableRealtimeMonitoring | Format-List
'=== 4. GPU ENGINE COUNTERS & CPU ==='
Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor | Where-Object { $_.Name -eq '_Total' } | Select-Object PercentProcessorTime, PercentPrivilegedTime, PercentDPCTime, PercentInterruptTime | Format-Table -AutoSize
'=== 5. THERMALS ==='
$r = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings' -EA SilentlyContinue
"ThermState=$($r.ThermState) Tmax=$([math]::Round($r.ThermTmax/1000,1))C GPU0=$([math]::Round($r.'gpuss-0'/1000,1))C Prime=$([math]::Round($r.'cpu-1-7'/1000,1))C"
