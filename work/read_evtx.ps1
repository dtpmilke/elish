$events = Get-WinEvent -Path "C:\elish-pc\work\System_boot_test.evtx" -MaxEvents 50
Write-Host "=== LAST 50 SYSTEM EVENTS ==="
foreach ($e in $events) {
    Write-Host ("[{0}] Id={1} Level={2} Provider={3} : {4}" -f $e.TimeCreated.ToString('HH:mm:ss'), $e.Id, $e.LevelDisplayName, $e.ProviderName, $e.Message.Replace("`r`n", " "))
}
