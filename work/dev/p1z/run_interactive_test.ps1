$ErrorActionPreference = 'Continue'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$devId = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'

Write-Output "=== INTERACTIVE P1Z TEST START ==="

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

Remove-Item "C:\elish\gpu\d3dtest.log" -ErrorAction SilentlyContinue

# Run D3D11 test in Interactive Console Session via itask.ps1
Write-Output "Triggering d3dtest.ps1 via itask.ps1 in console session..."
& powershell.exe -ExecutionPolicy Bypass -File C:\elish\gpu\itask.ps1 -Script "d3dtest.ps1 -Runs 3 -PauseSec 2" | Write-Output

# Wait 12 seconds for d3dtest to execute
Start-Sleep -Seconds 12

if (Test-Path "C:\elish\gpu\d3dtest.log") {
    Write-Output "=== D3DTEST.LOG ==="
    Get-Content "C:\elish\gpu\d3dtest.log" | Write-Output
} else {
    Write-Output "d3dtest.log not found yet, waiting 5 more seconds..."
    Start-Sleep -Seconds 5
    if (Test-Path "C:\elish\gpu\d3dtest.log") {
        Get-Content "C:\elish\gpu\d3dtest.log" | Write-Output
    } else {
        Write-Output "d3dtest.log still not found!"
    }
}

# Take screenshot in console session
Write-Output "Triggering shot.ps1 via itask.ps1..."
& powershell.exe -ExecutionPolicy Bypass -File C:\elish\gpu\itask.ps1 -Script "shot.ps1" | Write-Output
Start-Sleep -Seconds 4

if (Test-Path "C:\elish\gpu\shot.log") {
    Write-Output "=== SHOT.LOG ==="
    Get-Content "C:\elish\gpu\shot.log" -Tail 5 | Write-Output
}

# Always restore Start=4 for safety
Set-ItemProperty $svc Start 4 -Type DWord
try { Write-VolumeCache -DriveLetter C | Out-Null } catch {}
Write-Output "Safety Quiescence restored: QCDX Start = $((Get-ItemProperty $svc).Start)"
Write-Output "=== INTERACTIVE TEST COMPLETE ==="
