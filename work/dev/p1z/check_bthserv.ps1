$svc = Get-Service bthserv
Write-Output "bthserv Status: $($svc.Status)"

Add-Type -AssemblyName System.Runtime.WindowsRuntime
# Check Bluetooth radio state via UWP / WinRT if available
try {
    $asyncOp = [Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime]::GetRadiosAsync()
    # Or check via netsh or powershell
} catch {}

Get-PnpDevice -Class Bluetooth | Select-Object FriendlyName, Status, Problem | Format-Table -AutoSize
