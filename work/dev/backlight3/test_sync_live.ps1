$ErrorActionPreference = 'Continue'
$m = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods -EA SilentlyContinue | Select-Object -First 1
if ($m) {
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]60} | Out-Null
    Start-Sleep -Seconds 1
    Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]90} | Out-Null
    Start-Sleep -Seconds 1
}
Write-Host "=== brightness-sync.log ==="
Get-Content C:\elish\brightness-sync.log -Tail 10 -EA SilentlyContinue
Write-Host "=== elishbl.log ==="
Get-Content C:\Windows\elishbl.log -Tail 10 -EA SilentlyContinue
