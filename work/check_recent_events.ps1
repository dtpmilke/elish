$events = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 15 -ErrorAction SilentlyContinue
foreach ($e in $events) {
    Write-Output "[$($e.TimeCreated.ToString('HH:mm:ss'))] $($e.ProviderName) (Id=$($e.Id)): $($e.Message -replace '\r?\n', ' ')"
}
