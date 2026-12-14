$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$since = (Get-Date).AddHours(-2)
"SINCE=$($since.ToString('o')) NOW=$((Get-Date).ToString('o'))"
function Select-RecentEvents([hashtable]$Filter) {
    try { Get-WinEvent -FilterHashtable $Filter -MaxEvents 150 -ErrorAction Stop }
    catch {
        if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
    }
}
$application = @(Select-RecentEvents @{LogName='Application'; StartTime=$since; Id=1000,1001,1002})
$markers = '(?i)\b(?:explorer\.exe|dwm\.exe|SearchHost\.exe|StartMenuExperienceHost\.exe|ShellExperienceHost\.exe|LiveKernelEvent)\b'
$matched = @($application | ForEach-Object {
    $data = ($_.Properties | ForEach-Object Value) -join ' '
    $hit = [regex]::Match($data,$markers)
    if ($hit.Success) {
        [pscustomobject]@{ TimeCreated=$_.TimeCreated; Id=$_.Id; Provider=$_.ProviderName; Kind=$hit.Value; Record=$_.RecordId }
    }
})
"APPLICATION_CANDIDATES=$($application.Count) SHELL_OR_KERNEL_MATCHES=$($matched.Count)"
$matched | Format-Table -AutoSize
foreach ($channel in 'Microsoft-Windows-Dwm-Core/Operational','Microsoft-Windows-DxgKrnl/Operational') {
    try {
        $log = Get-WinEvent -ListLog $channel -ErrorAction Stop
        "CHANNEL=$channel ENABLED=$($log.IsEnabled)"
        if ($log.IsEnabled) {
            $events = @(Select-RecentEvents @{LogName=$channel; StartTime=$since; Level=1,2,3})
            "WARNING_OR_ERROR_COUNT=$($events.Count)"
            $events | Select-Object -First 10 TimeCreated,Id,ProviderName | Format-Table -AutoSize
        }
    } catch {
        "CHANNEL_QUERY_FAILED=$($_.FullyQualifiedErrorId)"
    }
}
