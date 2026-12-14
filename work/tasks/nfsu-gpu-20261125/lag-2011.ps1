$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$center = [DateTimeOffset]::Parse('2026-11-25T20:11:00+04:00')
$now = Get-Date
"NOW=$($now.ToString('o'))"
function Read-Events([hashtable]$Filter) {
    try { Get-WinEvent -FilterHashtable $Filter -MaxEvents 200 -ErrorAction Stop }
    catch {
        if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
    }
}
$start = $center.AddMinutes(-2).LocalDateTime
$end = $center.AddMinutes(3).LocalDateTime
$system = @(Read-Events @{LogName='System'; StartTime=$start; EndTime=$end; Level=1,2,3})
"SYSTEM_WARNING_ERROR=$($system.Count)"
$system | Group-Object -Property ProviderName,Id | Select-Object -First 15 Count,Name | Format-Table -AutoSize
$system | Where-Object { $_.ProviderName -eq 'Service Control Manager' -and $_.Id -eq 7031 } |
    Select-Object TimeCreated,Id,@{n='Service';e={$_.Properties[0].Value}} | Format-Table -AutoSize
$app = @(Read-Events @{LogName='Application'; StartTime=$start; EndTime=$end; Id=1000,1001,1002})
$interesting = @($app | Where-Object { (($_.Properties | ForEach-Object Value) -join ' ') -match
    '(?i)explorer\.exe|dwm\.exe|SearchHost\.exe|LiveKernelEvent|qcdx|AutoRun\.exe|setup\.exe|sihost\.exe' })
"APP_RECOVERY_CANDIDATES=$($app.Count) RELEVANT=$($interesting.Count)"
$interesting | Select-Object -First 15 TimeCreated,Id,ProviderName |
    Format-Table -AutoSize

$before = @{}
foreach ($p in Get-Process) {
    if ($null -ne $p.CPU) { $before[$p.Id] = [double]$p.CPU }
}
$sw = [Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds 2
$sample = @(Get-Process | ForEach-Object {
    if ($before.ContainsKey($_.Id) -and $null -ne $_.CPU -and $_.CPU -ge $before[$_.Id]) {
        [pscustomobject]@{ Process=$_.ProcessName; PID=$_.Id
            CpuSeconds=[Math]::Round(($_.CPU-$before[$_.Id]),2); RAM_MiB=[Math]::Round($_.WorkingSet64/1MB) }
    }
})
"LIVE_SAMPLE_SECONDS=$([Math]::Round($sw.Elapsed.TotalSeconds,2)) LOGICAL_CPUS=$env:NUMBER_OF_PROCESSORS"
$sample | Sort-Object CpuSeconds -Descending | Select-Object -First 10 | Format-Table -AutoSize
$sample | Where-Object Process -in 'explorer','dwm','AutoRun','setup','SearchHost' | Format-Table -AutoSize
Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk -Filter "Name='_Total'" |
    Select-Object CurrentDiskQueueLength,DiskBytesPersec,PercentDiskTime | Format-List
