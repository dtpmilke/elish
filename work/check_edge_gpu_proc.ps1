$proc = Get-CimInstance Win32_Process -Filter "ProcessId = 6316"
if ($proc) {
    Write-Host "Edge GPU process command line:"
    Write-Host $proc.CommandLine
}
