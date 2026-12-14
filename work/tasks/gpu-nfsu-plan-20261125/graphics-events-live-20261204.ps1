$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }

function Read-Events($Filter) {
    try { Get-WinEvent -FilterHashtable $Filter -ErrorAction Stop }
    catch {
        if ($_.FullyQualifiedErrorId -notmatch '^NoMatchingEventsFound[, ]') { throw }
    }
}

$start = [DateTimeOffset]::Parse('2026-12-04T18:55:47+04:00').LocalDateTime
$system = @(Read-Events @{LogName='System';StartTime=$start;Id=41,1001,4101})
$app = @(Read-Events @{LogName='Application';StartTime=$start;Id=1000,1001,1002})
Get-PnpDevice -PresentOnly -Class Display | Select-Object FriendlyName,Status,Problem | ConvertTo-Json -Compress
$os = Get-CimInstance Win32_OperatingSystem
"NOW=$([DateTimeOffset]::Now.ToString('o')) LAST_BOOT=$($os.LastBootUpTime.ToString('o'))"
"SYSTEM_EVENTS=$($system.Count)"
"RELEVANT_APPLICATION_EVENTS_BEGIN"
foreach ($entry in ($system + $app)) {
    $payload = ([xml]$entry.ToXml()).Event.EventData
    $named = [ordered]@{}
    $index = 0
    foreach ($item in $payload.Data) {
        if ($item -is [string]) { $named["Arg$index"] = $item }
        elseif ($item -is [System.Xml.XmlElement]) {
            $name = $item.GetAttribute('Name')
            if (!$name) { $name = "Arg$index" }
            $named[$name] = $item.InnerText
        }
        $index++
    }
    $joined = @($named.Values) -join ' '
    if ($entry.LogName -eq 'System' -or $joined -match '(?i)LiveKernelEvent|speed\.exe|explorer\.exe|dwm\.exe|notepad\.exe|qcdx|dxgkrnl') {
        $allow = 'EventName','P1','P2','P3','P4','StorePath','ReportId','AppName','ModuleName','ExceptionCode','FaultingApplicationPath','Arg0','Arg1','BugcheckCode'
        $visible = [ordered]@{}
        foreach ($name in $allow) { if ($named.Contains($name)) { $visible[$name] = $named[$name] } }
        [pscustomobject]@{At=$entry.TimeCreated.ToString('o'); Id=$entry.Id; Log=$entry.LogName; Provider=$entry.ProviderName; Record=$entry.RecordId; Data=$visible} | ConvertTo-Json -Compress -Depth 4
    }
}
foreach ($dumpDir in @("$env:WINDIR\LiveKernelReports\WATCHDOG","$env:WINDIR\Minidump")) {
    if (Test-Path -LiteralPath $dumpDir -PathType Container) {
        Get-ChildItem -LiteralPath $dumpDir -Filter '*.dmp' | Where-Object LastWriteTime -ge $start |
            Select-Object Name,LastWriteTimeUtc,Length | ConvertTo-Json -Compress
    }
}
