$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host.' }

$os = Get-CimInstance Win32_OperatingSystem
$driver = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$since = Get-Date -Year 2026 -Month 12 -Day 3 -Hour 15 -Minute 55 -Second 0 -Millisecond 0
'NOW={0:o} LAST_BOOT={1:o} BUILD={2} QCDX={3}' -f (Get-Date), $os.LastBootUpTime, $os.BuildNumber, $driver.State
$eventLogService = Get-Service -Name EventLog
$systemLog = Get-WinEvent -ListLog System
'EVENTLOG_SERVICE={0} SYSTEM_ENABLED={1} RECORDS={2} SYSTEM_LAST_WRITE={3:o} SINCE={4:o}' -f
    $eventLogService.Status, $systemLog.IsEnabled, $systemLog.RecordCount, $systemLog.LastWriteTime, $since
try {
    $timeline = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -MaxEvents 300)
    $timeline | Group-Object { $_.TimeCreated.ToString('yyyy-MM-dd HH:mm zzz') } | Sort-Object Name | ForEach-Object {
        'SYSTEM_MINUTE {0} COUNT={1}' -f $_.Name, $_.Count
    }
} catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
}

$providers = [ordered]@{
    'Microsoft-Windows-Kernel-General' = 1, 12, 13
    'Microsoft-Windows-Kernel-Boot' = 20, 27, 29, 30
    'Microsoft-Windows-Kernel-Power' = 41
    'Microsoft-Windows-WER-SystemErrorReporting' = 1001
    'volmgr' = 46, 161, 162
    'EventLog' = 6005, 6006, 6008
}
$events = foreach ($provider in $providers.Keys) {
    try {
        Get-WinEvent -FilterHashtable @{
            LogName = 'System'
            StartTime = $since
            ProviderName = $provider
            Id = $providers[$provider]
        }
    } catch {
        if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
    }
}
function Write-BootEvent($event, $group) {
    '{0} {1:o} ID={2} PROVIDER={3} RECORD={4}' -f $group, $event.TimeCreated, $event.Id, $event.ProviderName, $event.RecordId
    $xml = [xml]$event.ToXml()
    foreach ($field in $xml.Event.EventData.Data) {
        '  {0}={1}' -f $field.Name, $field.InnerText
    }
}

foreach ($event in @($events | Sort-Object RecordId)) {
    Write-BootEvent $event 'EVENT'
}
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 12, 13 } -MaxEvents 6 |
    ForEach-Object { Write-BootEvent $_ 'RECENT_KERNEL_GENERAL' }
'BOOT_EVENTS_READBACK_OK'
