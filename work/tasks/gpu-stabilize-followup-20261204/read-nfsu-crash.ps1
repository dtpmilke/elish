$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }

function Read-Fields($Event) {
    $fields = @{}
    foreach ($item in ([xml]$Event.ToXml()).Event.EventData.Data) {
        if ($item.Name) { $fields[$item.Name] = $item.'#text' }
    }
    return $fields
}

$filter = '*[System[EventRecordID=51385 or EventRecordID=51386]]'
foreach ($event in Get-WinEvent -LogName Application -FilterXPath $filter) {
    $fields = Read-Fields $event
    if ($event.Id -eq 1000 -and $fields.AppName -ieq 'Speed.exe') {
        [pscustomobject]@{
            Time = $event.TimeCreated.ToString('o'); Id = $event.Id; PID = $fields.ProcessId
            Module = $fields.ModuleName; Version = $fields.ModuleVersion; Offset = $fields.FaultingOffset
            Exception = $fields.ExceptionCode
        } | ConvertTo-Json -Compress
    } elseif ($event.Id -eq 1001 -and $fields.P1 -ieq 'Speed.exe') {
        $relative = ($fields.StorePath -replace '^\\\\\?\\', '')
        if ($relative -match '(?i)^C:\\ProgramData\\Microsoft\\Windows\\WER\\ReportArchive\\AppCrash_Speed\.exe_[^\\]+$' -and
            (Test-Path -LiteralPath $relative -PathType Container)) {
            $dumps = @(Get-ChildItem -LiteralPath $relative -File | Where-Object Extension -in '.dmp','.mdmp','.hdmp')
            [pscustomobject]@{
                Time = $event.TimeCreated.ToString('o'); Id = $event.Id; ReportId = $fields.ReportId
                ArchivedDumps = @($dumps | Select-Object Name,Length)
            } | ConvertTo-Json -Depth 3 -Compress
        } else {
            "WER archive unavailable for record $($event.RecordId)"
        }
    }
}
