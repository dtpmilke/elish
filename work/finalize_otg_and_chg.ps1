$ErrorActionPreference = 'Continue'

# 1. Create C:\elish\enable_otg.ps1
$otgScript = @'
$ErrorActionPreference = 'SilentlyContinue'
$prmKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
& pnputil /restart-device "ACPI\QCOM0597\0" | Out-Null
# Keep RoleSwitchMode=3 in registry as safety net for clean boot with PC cable
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 3 -Type DWord
Start-Sleep -Seconds 2

# Ensure elishotg service exists and run one-shot QSCRATCH/UTMI_CLK setup
sc.exe create elishotg type= kernel start= demand binPath= C:\Windows\System32\drivers\elishotg.sys | Out-Null
sc.exe start elishotg | Out-Null
Start-Sleep -Milliseconds 500
sc.exe stop elishotg | Out-Null
Start-Sleep -Milliseconds 500

# Restart USB Root Hub 3.0 so connected USB devices enumerate cleanly
$hub = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\ROOT_HUB30\*' } | Select-Object -First 1
if ($hub) {
    & pnputil /restart-device $hub.InstanceId | Out-Null
}
'@
[IO.File]::WriteAllText("C:\elish\enable_otg.ps1", $otgScript, [Text.Encoding]::ASCII)
Write-Host "Created C:\elish\enable_otg.ps1"

# 2. Register Scheduled Task \elish\AutoUSBOTG (runs at startup + 15s delay, as SYSTEM, on battery too)
$act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\enable_otg.ps1"
$trg = New-ScheduledTaskTrigger -AtStartup
$trg.Delay = "PT15S"
$pr  = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskPath "\elish\" -TaskName "AutoUSBOTG" -Action $act -Trigger $trg -Principal $pr -Settings $cfg -Force | Out-Null
Write-Host "Registered Scheduled Task \elish\AutoUSBOTG"

# 3. Create Desktop shortcut "USB OTG.lnk"
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut("C:\Users\user\Desktop\USB OTG.lnk")
$sc.TargetPath = "powershell.exe"
$sc.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\enable_otg.ps1"
$sc.WorkingDirectory = "C:\elish"
$sc.Save()
Write-Host "Created Desktop shortcut USB OTG.lnk"

# 4. Raise elishbat charging limit from 800mA (0x10) to 1500mA (0x1E) + enable thermal guard (ChgTempCtl=1)
$batKey = "HKLM:\SYSTEM\CurrentControlSet\Services\elishbat"
Set-ItemProperty -Path $batKey -Name "ChgIclForce" -Value 0x1E -Type DWord
Set-ItemProperty -Path $batKey -Name "ChgIclMax"   -Value 0x1E -Type DWord
Set-ItemProperty -Path $batKey -Name "ChgTempCtl"  -Value 1    -Type DWord
Write-Host "Updated elishbat: ChgIclForce=0x1E (1500mA), ChgIclMax=0x1E, ChgTempCtl=1"

& pnputil /restart-device "ROOT\ELISHBAT\0000" 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 2
$cur = Get-ItemProperty $batKey | Select-Object ChgCtl, ChgIclForce, ChgCtlIcl, ChgTempCtl, ChgCtlErr
Write-Host "elishbat state: ChgCtl=$($cur.ChgCtl) Force=$($cur.ChgIclForce) AppliedIcl=$($cur.ChgCtlIcl) TempCtl=$($cur.ChgTempCtl) Err=$($cur.ChgCtlErr)"

# 5. Flush volume cache C:
Write-VolumeCache -DriveLetter C
Write-Host "ALL_DONE_OK"
