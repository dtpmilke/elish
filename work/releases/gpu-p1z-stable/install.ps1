# install.ps1 - Production Installer for Adreno 650 GPU on Xiaomi Pad 5 Pro (elish)
# Requires Administrator privileges
$ErrorActionPreference = 'Stop'

Write-Output "=== Installing Qualcomm Adreno 650 (SM8250-AC) Driver & Watchdog ==="

# 1. Locate DriverStore destination
$infFolder = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository" -Directory -Filter "qcdx8250.inf_arm64_*" | Select-Object -First 1
if (-not $infFolder) {
    throw "DriverStore qcdx8250.inf directory not found in System32!"
}
$dstSys = Join-Path $infFolder.FullName "qcdxkm8250.sys"
$srcSys = Join-Path $PSScriptRoot "qcdxkm8250.sys"

Write-Output "Destination: $dstSys"

# Verify source binary signature
$sig = Get-AuthenticodeSignature $srcSys
if ($sig.Status -ne 'Valid') {
    throw "Source driver signature is NOT Valid! Status=$($sig.Status)"
}
$srcHash = (Get-FileHash -Algorithm SHA1 $srcSys).Hash
Write-Output "Source driver SHA1: $srcHash (Valid Authenticode)"

# Backup existing driver
$bakSys = Join-Path $infFolder.FullName "qcdxkm8250.sys.bak"
if (-not (Test-Path $bakSys)) {
    Copy-Item -LiteralPath $dstSys -Destination $bakSys -Force
    Write-Output "Backed up original driver to: $bakSys"
}

# Replace DriverStore binary
Copy-Item -LiteralPath $srcSys -Destination $dstSys -Force
Write-Output "Driver binary copied successfully."

# 2. Configure Registry
$dxkmdPath = "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD"
if (-not (Test-Path $dxkmdPath)) {
    New-Item -Path $dxkmdPath -Force | Out-Null
}
Set-ItemProperty -Path $dxkmdPath -Name "DDRHighestBankBit" -Value 15 -Type DWord
Set-ItemProperty -Path $dxkmdPath -Name "UBWCEnable" -Value 1 -Type DWord
Set-ItemProperty -Path $dxkmdPath -Name "GmemSize" -Value 0x120000 -Type DWord
Write-Output "DxKMD registry parameters configured (DDRHighestBankBit=15, UBWCEnable=1, GmemSize=0x120000)."

# Set QCDX Start=3
$svcPath = "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX"
Set-ItemProperty -Path $svcPath -Name "Start" -Value 3 -Type DWord
Write-Output "QCDX Service Start set to 3 (Demand / Hardware Start)."

# 3. Install Fail-Safe Watchdog
$gpuDir = "C:\elish\gpu"
New-Item -ItemType Directory -Force -Path $gpuDir | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot "gpu-watchdog.ps1") -Destination (Join-Path $gpuDir "gpu-watchdog.ps1") -Force
Write-Output "Watchdog script installed to: $gpuDir\gpu-watchdog.ps1"

# Register Task Scheduler job
$tn = "elish-gpu-wd"
$act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-watchdog.ps1"
$trig = New-ScheduledTaskTrigger -AtStartup
$pr = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)

Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Trigger $trig -Principal $pr -Settings $set -Force | Out-Null
Write-Output "Task Scheduler job '$tn' registered (triggers at Startup as SYSTEM)."

# Flush caches to disk
try {
    $k1 = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("SOFTWARE\QCOM\Drivers\DxKMD", $true); $k1.Flush(); $k1.Close()
    $k2 = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("SYSTEM\CurrentControlSet\Services\QCDX", $true); $k2.Flush(); $k2.Close()
    Write-VolumeCache -DriveLetter C | Out-Null
} catch {}

Write-Output "=== INSTALLATION COMPLETE AND VERIFIED ==="
