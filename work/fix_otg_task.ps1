Disable-ScheduledTask -TaskPath '\elish\' -TaskName 'AutoUSBOTG' -ErrorAction SilentlyContinue | Out-Null
$t = Get-ScheduledTask -TaskPath '\elish\' -TaskName 'AutoUSBOTG' -ErrorAction SilentlyContinue
Write-Host "AutoUSBOTG State: $($t.State)"

$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut('C:\Users\user\Desktop\USB OTG.lnk')
$lnk.TargetPath = 'powershell.exe'
$lnk.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\enable_otg.ps1 -Manual'
$lnk.IconLocation = 'shell32.dll,22'
$lnk.Save()
Write-Host "USB OTG.lnk updated"

$prm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters' -ErrorAction SilentlyContinue
Write-Host "RoleSwitchMode: $($prm.RoleSwitchMode)"

Write-Host "--- FlatOut2 / Game Errors ---"
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2} -MaxEvents 10 -ErrorAction SilentlyContinue |
  ForEach-Object { "$($_.TimeCreated.ToString('HH:mm:ss')) | $($_.ProviderName) | $($_.Message.Split([Environment]::NewLine)[0])" }
