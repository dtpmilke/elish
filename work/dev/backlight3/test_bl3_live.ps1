$ErrorActionPreference = 'Continue'
sc.exe query elishbl
Get-FileHash C:\Windows\System32\drivers\elishbl.sys -Algorithm SHA1 | Format-List
cmd /c "schtasks /Change /TN \elish-brightness-sync /Disable 2>&1"
Get-Process ElishBrightnessSync -EA SilentlyContinue | Stop-Process -Force -EA SilentlyContinue

$m = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods -EA SilentlyContinue | Select-Object -First 1
if ($m) {
    $cur = (Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object -First 1).CurrentBrightness
    Write-Host "Current WMI brightness: $cur%"
    $testPct = if ($cur -eq 55) { 65 } else { 55 }
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]$testPct} | Out-Null
    Start-Sleep -Seconds 1
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]$cur} | Out-Null
    Start-Sleep -Seconds 1
} else {
    Write-Warning "WmiMonitorBrightnessMethods not found"
}

Write-Host "=== elishbl.log tail ==="
Get-Content C:\Windows\elishbl.log -Tail 20 -EA SilentlyContinue
