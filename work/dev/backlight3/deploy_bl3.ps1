$ErrorActionPreference = 'Stop'
$drv = 'C:\Windows\System32\drivers\elishbl.sys'
$bak = 'C:\Windows\System32\drivers\elishbl.sys.bak_bl2'
$new = 'C:\elish\pkg\elishbl-bl3.sys'

if (-not (Test-Path $new)) { throw "Missing $new" }
sc.exe stop elishbl | Out-Host
Start-Sleep -Seconds 1
if (-not (Test-Path $bak)) { Copy-Item $drv $bak -Force }
Copy-Item $new $drv -Force

$out = sc.exe start elishbl 2>&1 | Out-String
Write-Host $out
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Start failed, rolling back..."
    Copy-Item $bak $drv -Force
    sc.exe start elishbl | Out-Host
    exit 1
}

Start-Sleep -Seconds 2
# Disable user-space bridge and test native WMI brightness
cmd /c "schtasks /Change /TN \elish-brightness-sync /Disable 2>&1" | Out-Host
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
Get-Content C:\Windows\elishbl.log -Tail 15 -EA SilentlyContinue | Out-Host
Get-FileHash $drv -Algorithm SHA1 | Format-List
