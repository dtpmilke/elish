$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$since = (Get-Date).AddDays(-3)
'NOW={0:o} LAST_BOOT={1:o} SINCE={2:o}' -f (Get-Date), $boot, $since

try {
    $events = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 41, 46, 161, 162, 1001, 1074, 6008; StartTime = $since })
} catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
    $events = @()
}
$events = @($events | Where-Object {
    ($_.Id -eq 41 -and $_.ProviderName -eq 'Microsoft-Windows-Kernel-Power') -or
    ($_.Id -eq 1001 -and $_.ProviderName -in 'Microsoft-Windows-WER-SystemErrorReporting', 'BugCheck') -or
    ($_.Id -in 46, 161, 162 -and $_.ProviderName -eq 'volmgr') -or
    ($_.Id -eq 1074 -and $_.ProviderName -eq 'User32') -or
    ($_.Id -eq 6008 -and $_.ProviderName -eq 'EventLog')
})
"SYSTEM_EVENTS=$($events.Count)"
foreach ($event in $events) {
    'EVENT {0:o} ID={1} PROVIDER={2} RECORD={3}' -f $event.TimeCreated, $event.Id, $event.ProviderName, $event.RecordId
    $xml = [xml]$event.ToXml()
    foreach ($field in $xml.SelectNodes("/*[local-name()='Event']/*[local-name()='EventData']/*[local-name()='Data']")) {
        '  {0}={1}' -f $field.GetAttribute('Name'), $field.InnerText
    }
}

$crash = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl'
'CRASH_CONTROL CrashDumpEnabled={0} DumpFile={1} MinidumpDir={2}' -f $crash.CrashDumpEnabled, $crash.DumpFile, $crash.MinidumpDir
$kernelDump = if ($crash.DumpFile) { [Environment]::ExpandEnvironmentVariables($crash.DumpFile) } else { Join-Path $env:SystemRoot 'MEMORY.DMP' }
$miniDir = if ($crash.MinidumpDir) { [Environment]::ExpandEnvironmentVariables($crash.MinidumpDir) } else { Join-Path $env:SystemRoot 'Minidump' }
foreach ($path in $kernelDump, $miniDir) {
    if (-not (Test-Path -LiteralPath $path)) { "DUMP_PATH_ABSENT=$path"; continue }
    $item = Get-Item -LiteralPath $path
    $files = if ($item.PSIsContainer) { Get-ChildItem -LiteralPath $path -File -Filter '*.dmp' } else { $item }
    $files | Sort-Object LastWriteTime -Descending | Select-Object -First 12 | ForEach-Object {
        'DUMP {0:o} BYTES={1} PATH={2}' -f $_.LastWriteTime, $_.Length, $_.FullName
    }
}
'BUGCHECK_READBACK_OK'
