$main = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -notmatch '--type=' }
if ($main) {
    Write-Host "Main PID: $($main.ProcessId)"
    Write-Host "CommandLine: $($main.CommandLine)"
}
