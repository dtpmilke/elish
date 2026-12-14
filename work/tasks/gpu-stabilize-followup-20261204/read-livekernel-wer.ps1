$since = (Get-Date).AddHours(-3)
$events = Get-WinEvent -FilterHashtable @{ LogName = 'Application'; Id = 1001; StartTime = $since } -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -eq 'Windows Error Reporting' } |
  Select-Object -First 20
foreach ($e in $events) {
  Write-Output ("EVENT_TIME={0} RECORD={1}" -f $e.TimeCreated.ToString('o'), $e.RecordId)
  Write-Output ($e.Message -replace '\r?\n', ' | ')
}
Write-Output ("LIVEKERNEL_COUNT={0}" -f @($events).Count)
