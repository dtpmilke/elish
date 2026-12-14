$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$t=[DateTimeOffset]::Parse('2026-12-04T19:09:38.8922488+04:00').LocalDateTime
foreach ($source in @(@{Log='Security';Id=4688},@{Log='Microsoft-Windows-Sysmon/Operational';Id=1})) {
    $log=$source.Log
    try {
        $info=Get-WinEvent -ListLog $log -ErrorAction Stop
        "LOG=$log ENABLED=$($info.IsEnabled)"
        $filter=@{LogName=$log;Id=$source.Id;StartTime=$t.AddSeconds(-30);EndTime=$t.AddSeconds(12)}
        $events=@(Get-WinEvent -FilterHashtable $filter -ErrorAction Stop)
        $matches=@($events | Where-Object { $_.ToXml() -match '(?i)shutdown\.exe' })
        "WINDOW_EVENTS=$($events.Count) SHUTDOWN_MATCHES=$($matches.Count)"
        foreach ($event in $matches) {
            $fields=[ordered]@{}
            foreach ($d in ([xml]$event.ToXml()).Event.EventData.Data) {
                $name=$d.GetAttribute('Name')
                if ($name -in @('NewProcessName','ParentProcessName','ProcessId','NewProcessId','ParentImage','Image','ParentProcessId','User','SubjectUserName')) { $fields[$name]=$d.InnerText }
            }
            [pscustomobject]@{At=$event.TimeCreated.ToString('o');Record=$event.RecordId;Fields=$fields}|ConvertTo-Json -Compress -Depth 3
        }
    } catch { "LOG=$log QUERY_STATUS=$($_.FullyQualifiedErrorId)" }
}
