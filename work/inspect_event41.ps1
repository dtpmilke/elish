$events = Get-WinEvent -Path 'C:\elish-pc\work\System.evtx' | Where-Object { $_.Id -eq 41 } | Select-Object -First 3
foreach ($e in $events) {
    [xml]$xml = $e.ToXml()
    Write-Output "--- Event 41 at $($e.TimeCreated) ---"
    foreach ($d in $xml.Event.EventData.Data) {
        if ($d.Name -match 'Bugcheck|PowerButtonTimestamp') {
            Write-Output "$($d.Name) = $($d.'#text')"
        }
    }
}
