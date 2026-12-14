$gd = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
$sched = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler" -ErrorAction SilentlyContinue

Write-Output "=== GraphicsDrivers ==="
$gd.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Select-Object Name, Value

Write-Output "=== Scheduler ==="
$sched.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Select-Object Name, Value
