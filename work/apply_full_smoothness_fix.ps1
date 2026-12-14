# apply_full_smoothness_fix.ps1
# Comprehensive fix for UI freezes, cold open latency, and display blinks on Xiaomi Pad 5 Pro

Write-Host "=== [1/4] Configuring TDR Watchdog & GPU Preemption ==="
# 1. TDR Delays: Prevent display reset/blink during cold shader compiles
$gfxDrivers = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
Set-ItemProperty -Path $gfxDrivers -Name "TdrDelay" -Value 10 -Type DWord
Set-ItemProperty -Path $gfxDrivers -Name "TdrDdiDelay" -Value 10 -Type DWord
Set-ItemProperty -Path $gfxDrivers -Name "TdrLevel" -Value 3 -Type DWord
Write-Host "  TdrDelay set to 10s, TdrDdiDelay set to 10s, TdrLevel set to 3"

# 2. Enable GPU Preemption for DWM
$schedPath = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler"
if (-not (Test-Path $schedPath)) { New-Item -Path $schedPath -Force | Out-Null }
Set-ItemProperty -Path $schedPath -Name "EnablePreemption" -Value 1 -Type DWord
Write-Host "  GPU Preemption enabled for DWM responsiveness"

Write-Host "`n=== [2/4] Enabling GPU DCVS & Minimum Performance Pstate ==="
# Enable DCVS and set MinClampPstate = 4 (587 MHz) across all driver keys
$classes = @(
    "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002",
    "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003"
)

foreach ($c in $classes) {
    if (Test-Path $c) {
        Set-ItemProperty -Path $c -Name "DisableDCVS" -Value 0 -Type DWord
        Set-ItemProperty -Path $c -Name "MinClampPstate" -Value 4 -Type DWord
        Set-ItemProperty -Path $c -Name "MaxClampPstate" -Value 8 -Type DWord
        Set-ItemProperty -Path $c -Name "PreventPowerCollapse" -Value 1 -Type DWord
        Set-ItemProperty -Path $c -Name "ForceActive" -Value 1 -Type DWord
        Set-ItemProperty -Path $c -Name "UBWCEnable" -Value 1 -Type DWord
        Set-ItemProperty -Path $c -Name "DDRHighestBankBit" -Value 15 -Type DWord
        Write-Host "  Tuned $c"
    }
}

# Software DxKMD keys
$qcomKeys = @(
    "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD",
    "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DCVS",
    "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL"
)

foreach ($k in $qcomKeys) {
    if (-not (Test-Path $k)) { New-Item -Path $k -Force -Recurse | Out-Null }
    Set-ItemProperty -Path $k -Name "MinClampPstate" -Value 4 -Type DWord
    Set-ItemProperty -Path $k -Name "MaxClampPstate" -Value 8 -Type DWord
    Set-ItemProperty -Path $k -Name "PreventPowerCollapse" -Value 1 -Type DWord
    Set-ItemProperty -Path $k -Name "ForceActive" -Value 1 -Type DWord
    Write-Host "  Tuned $k"
}

# Ensure GPU System Cache is active
$gfxPath = "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS"
if (-not (Test-Path $gfxPath)) { New-Item -Path $gfxPath -Force | Out-Null }
Set-ItemProperty -Path $gfxPath -Name "EnableSystemCache" -Value 1 -Type DWord
Set-ItemProperty -Path $gfxPath -Name "EnableSysCacheForGpuhtw" -Value 1 -Type DWord
Set-ItemProperty -Path $gfxPath -Name "FlushTLBOnEverySubmit" -Value 0 -Type DWord

Write-Host "`n=== [3/4] Creating Silent Shell & Flyout Pre-warmer ==="
# Deploy a pre-warming script that runs silently at logon
$prewarmScript = @'
# Pre-warms XAML islands, shaders, and hardware queries for instant UI
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class PrewarmUtil {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    public static void PressWinKey(byte key) {
        keybd_event(0x5B, 0, 0, UIntPtr.Zero);
        keybd_event(key, 0, 0, UIntPtr.Zero);
        keybd_event(key, 0, 0x0002, UIntPtr.Zero);
        keybd_event(0x5B, 0, 0x0002, UIntPtr.Zero);
    }
    public static void PressEsc() {
        keybd_event(0x1B, 0, 0, UIntPtr.Zero);
        keybd_event(0x1B, 0, 0x0002, UIntPtr.Zero);
    }
}
"@

# Wait for desktop to settle after login
Start-Sleep -Seconds 4

# 1. Momentarily touch Quick Settings (Win+A) to warm XAML, Bluetooth, Wi-Fi, and Battery queries
[PrewarmUtil]::PressWinKey(0x41)
Start-Sleep -Milliseconds 600
[PrewarmUtil]::PressEsc()

# 2. Momentarily touch Start Menu to warm StartMenuExperienceHost
Start-Sleep -Milliseconds 400
[PrewarmUtil]::PressWinKey(0x5B)
Start-Sleep -Milliseconds 400
[PrewarmUtil]::PressEsc()
'@

$prewarmPath = "C:\elish\elish_prewarm.ps1"
$prewarmScript | Set-Content -Encoding UTF8 $prewarmPath

# Register Scheduled Task to run at user logon
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File $prewarmPath"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "user"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)

Register-ScheduledTask -TaskName "elish-ui-prewarm" -Action $action -Trigger $trigger -Settings $settings -User "user" -Force | Out-Null
Write-Host "  Registered scheduled task 'elish-ui-prewarm' (At logon for user 'user')"

Write-Host "`n=== [4/4] Verifying Configuration ==="
Write-Host "TDR Settings:"
Get-ItemProperty $gfxDrivers | Select-Object TdrDelay, TdrDdiDelay, TdrLevel | Format-List | Out-String | Write-Host

Write-Host "Class 0003 Settings:"
Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003" | 
    Select-Object DisableDCVS, MinClampPstate, MaxClampPstate, PreventPowerCollapse, ForceActive | Format-List | Out-String | Write-Host

Write-Host "DxKMD GRAPHICS_FREQ_CONTROL Settings:"
Get-ItemProperty "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL" | Format-List | Out-String | Write-Host

Write-Host "ALL SETTINGS APPLIED CLEANLY!"
