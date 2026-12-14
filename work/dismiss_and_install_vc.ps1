# 1. Close modal dialogs in interactive session by simulating Enter key
$pressEnter = @'
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
'@
$pressEnter | Set-Content -Encoding ASCII 'C:\elish\press_enter.ps1'

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\press_enter.ps1'
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'press_enter' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'press_enter'
Start-Sleep -Seconds 2
Unregister-ScheduledTask -TaskName 'press_enter' -Confirm:$false -ErrorAction SilentlyContinue

# 2. Install VC++ 2015-2022 x86 Redistributable via winget
Write-Host "Installing Microsoft Visual C++ Redistributable (x86)..."
winget install Microsoft.VCRedist.2015+.x86 --accept-source-agreements --accept-package-agreements

# Also ensure arm64 and x64 are installed
Write-Host "Checking VC++ Redistributable (arm64)..."
winget install Microsoft.VCRedist.2015+.arm64 --accept-source-agreements --accept-package-agreements

# 3. Take screenshot to verify
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
