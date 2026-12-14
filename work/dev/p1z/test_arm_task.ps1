$ErrorActionPreference = 'Continue'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$devId = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'

Write-Output "=== TEST ARM & SCHEDULED D3D11 DRAW ==="

# Set Start=3
Set-ItemProperty $svc Start 3 -Type DWord
Write-Output "QCDX Start set to 3"

# Restart device
Write-Output "Restarting GPU device via pnputil..."
pnputil /enable-device $devId | Out-Null
pnputil /restart-device $devId | Out-String | Write-Output

# Wait 8 seconds for driver init
Start-Sleep -Seconds 8

$dev = Get-PnpDevice -InstanceId $devId
Write-Output "GPU Device Status: $($dev.Status), Problem: $($dev.Problem)"

$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" -ErrorAction SilentlyContinue
if ($drv) {
    Write-Output "QCDX Driver State: $($drv.State)"
}

# Run D3D11 draw via scheduled task (SYSTEM)
Write-Output "Triggering runexe.ps1 via scheduled task..."
& powershell.exe -ExecutionPolicy Bypass -File C:\elish\gpu\runexe.ps1 | Write-Output

# Wait 5 seconds for task execution
Start-Sleep -Seconds 5

# Check d3d11-draw.log
if (Test-Path "C:\elish\gpu\d3d11-draw.log") {
    Write-Output "=== D3D11-DRAW.LOG ==="
    Get-Content "C:\elish\gpu\d3d11-draw.log" | Write-Output
} else {
    Write-Output "d3d11-draw.log not found!"
}

# Always restore Start=4 for safety
Set-ItemProperty $svc Start 4 -Type DWord
try { Write-VolumeCache -DriveLetter C | Out-Null } catch {}
Write-Output "Safety Quiescence restored: QCDX Start = $((Get-ItemProperty $svc).Start)"
Write-Output "=== TEST COMPLETE ==="
