# apply_vram_and_mem_tune.ps1
Write-Host "=== [1/4] Allocating Dedicated Video Memory for Adreno 650 ==="
# 1 GB dedicated VRAM = 1073741824 bytes = 0x40000000
$vramBytes = 1073741824

$classes = @(
    "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002",
    "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003"
)

foreach ($c in $classes) {
    if (Test-Path $c) {
        Set-ItemProperty -Path $c -Name "HardwareInformation.MemorySize" -Value $vramBytes -Type DWord
        Write-Host "  Set HardwareInformation.MemorySize = 1024 MB in $c"
    }
}

# DirectX MaxDedicatedVideoMemory
$dxPath = "HKLM:\SOFTWARE\Microsoft\DirectX"
if (-not (Test-Path $dxPath)) { New-Item -Path $dxPath -Force | Out-Null }
Set-ItemProperty -Path $dxPath -Name "MaxDedicatedVideoMemory" -Value $vramBytes -Type DWord
Write-Host "  Set DirectX MaxDedicatedVideoMemory = 1024 MB"

# GraphicsDrivers MemoryManager
$mmPath = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MemoryManager"
if (-not (Test-Path $mmPath)) { New-Item -Path $mmPath -Force | Out-Null }
Set-ItemProperty -Path $mmPath -Name "DedicatedSegmentSize" -Value $vramBytes -Type DWord
Write-Host "  Set GraphicsDrivers\MemoryManager DedicatedSegmentSize = 1024 MB"

Write-Host "`n=== [2/4] Resetting Edge GPU Crash State ==="
# Kill Edge to safely edit Local State
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 1

$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $content = Get-Content $lsPath -Raw
    # Reset variations_crash_streak to 0
    $content = $content -replace '"variations_crash_streak":\s*\d+', '"variations_crash_streak": 0'
    $content | Set-Content $lsPath -Encoding UTF8
    Write-Host "  Reset Edge variations_crash_streak to 0"
}

Write-Host "`n=== [3/4] Configuring Edge Hardware Acceleration Policies ==="
$edgePolicyPath = "HKLM:\SOFTWARE\Policies\Microsoft\Edge"
if (-not (Test-Path $edgePolicyPath)) { New-Item -Path $edgePolicyPath -Force | Out-Null }
# Enable Hardware Acceleration in Edge
Set-ItemProperty -Path $edgePolicyPath -Name "HardwareAccelerationModeEnabled" -Value 1 -Type DWord
Write-Host "  Enforced Edge HardwareAccelerationModeEnabled = 1"

Write-Host "`n=== [4/4] Verifying Configuration ==="
Get-ItemProperty $classes[1] | Select-Object 'HardwareInformation.MemorySize', DisableDCVS, MinClampPstate | Format-List | Out-String | Write-Host
Get-ItemProperty $dxPath | Select-Object MaxDedicatedVideoMemory | Format-List | Out-String | Write-Host
Get-ItemProperty $mmPath | Select-Object DedicatedSegmentSize | Format-List | Out-String | Write-Host

Write-Host "VRAM and Edge Memory Tuning Complete!"
