$p = Get-CimInstance Win32_Process -Filter "ProcessId=2304"
$owner = Invoke-CimMethod -InputObject $p -MethodName GetOwner
Write-Output "PID 2304 Owner: $($owner.User) Domain: $($owner.Domain)"
Write-Output "CommandLine: $($p.CommandLine)"
