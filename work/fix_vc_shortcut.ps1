$vcDir = "C:\Games\GTAVC\GTA Vice City"
$wsh = New-Object -ComObject WScript.Shell
$lnkPath = "C:\Users\user\Desktop\GTA Vice City.lnk"
$sc = $wsh.CreateShortcut($lnkPath)
$sc.TargetPath = "$vcDir\gta-vc.exe"
$sc.WorkingDirectory = $vcDir
$sc.Save()
Write-Host "Updated Desktop shortcut -> $vcDir\gta-vc.exe"
Write-Host "RoleSwitchMode = $((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters' -Name RoleSwitchMode).RoleSwitchMode)"
