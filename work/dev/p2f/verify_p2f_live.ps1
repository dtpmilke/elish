$ErrorActionPreference = 'Continue'
sc.exe query qcdx
sc.exe query elishbl
Get-FileHash C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys -Algorithm SHA1 | Format-List

# Disable user-space ElishBrightnessSync to verify pure kernel-mode callback
cmd /c "schtasks /Change /TN \elish-brightness-sync /Disable 2>&1"
Get-Process ElishBrightnessSync -EA SilentlyContinue | Stop-Process -Force -EA SilentlyContinue
Start-Sleep -Seconds 6

$m = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods -EA SilentlyContinue | Select-Object -First 1
if ($m) {
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]55} | Out-Null
    Start-Sleep -Seconds 1
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]85} | Out-Null
    Start-Sleep -Seconds 1
} else {
    Write-Warning "WmiMonitorBrightnessMethods not found"
}

Write-Host "=== elishbl.log tail ==="
Get-Content C:\Windows\elishbl.log -Tail 15 -EA SilentlyContinue
