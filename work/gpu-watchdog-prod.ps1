# gpu-watchdog-prod.ps1 - Production Fail-Safe Watchdog for QCDX Adreno 650 & Platform Health
# Registered in Task Scheduler as 'elish-gpu-wd' (Triggers at Boot as SYSTEM)
$ErrorActionPreference = 'Continue'
$d = 'C:\elish\gpu'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$svcSub = 'SYSTEM\CurrentControlSet\Services\QCDX'
$devId = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$flag = "$d\boot_in_progress.flag"
$logf = "$d\log.txt"

function Log($m) {
    $s = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [WATCHDOG] $m"
    try { Add-Content -LiteralPath $logf -Value $s -ErrorAction SilentlyContinue } catch {}
    Write-Output $s
}

New-Item -ItemType Directory -Force $d | Out-Null

Log "Watchdog started at boot"

# Platform Health: normalize Guard flags so TSENS & Sleepst start without Code 10
try {
    Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens' -Name Guard -Value 0 -Type DWord -ErrorAction SilentlyContinue
    Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst' -Name Guard -Value 0 -Type DWord -ErrorAction SilentlyContinue
    $ts = Get-PnpDevice -InstanceId 'ROOT\ELISHTSENS\0000' -ErrorAction SilentlyContinue
    if ($ts -and $ts.Status -ne 'OK') {
        Log "Restarting ELISHTSENS..."
        pnputil /restart-device 'ROOT\ELISHTSENS\0000' | Out-Null
    }
    $sl = Get-PnpDevice -InstanceId 'ROOT\ELISHSLEEPST\0000' -ErrorAction SilentlyContinue
    if ($sl -and $sl.Status -ne 'OK') {
        Log "Restarting ELISHSLEEPST..."
        pnputil /restart-device 'ROOT\ELISHSLEEPST\0000' | Out-Null
    }
} catch {
    Log "Platform health check error: $_"
}

# 1. Check for dirty boot flag
if (Test-Path -LiteralPath $flag) {
    Log "WARNING: Previous boot did not clear boot_in_progress.flag! Possible crash or hang."
    Log "FAILSAFE TRIGGERED: Setting QCDX Start=4 for recovery fallback."
    Set-ItemProperty $svc Start 4 -Type DWord -ErrorAction SilentlyContinue
    try {
        $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true)
        $k.Flush(); $k.Close()
        Write-VolumeCache -DriveLetter C | Out-Null
    } catch {}
    Remove-Item -LiteralPath $flag -Force -ErrorAction SilentlyContinue
    Log "Failsafe active: Next boot will use BasicDisplay (Start=4). Exiting."
    exit 1
}

# 2. Mark this boot as in-progress
Set-Content -LiteralPath $flag -Value (Get-Date -Format s)
Log "Created boot_in_progress.flag, monitoring Adreno 650 startup..."

# 3. Ensure QCDX is configured for Start=3
$curStart = (Get-ItemProperty $svc).Start
if ($curStart -ne 3) {
    Log "Current Start=$curStart; updating to Start=3"
    Set-ItemProperty $svc Start 3 -Type DWord
    try {
        $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true)
        $k.Flush(); $k.Close()
        Write-VolumeCache -DriveLetter C | Out-Null
    } catch {}
}

# 4. Wait for QCDX and PnP device to reach healthy RUNNING / OK state
$t0 = Get-Date
$healthy = $false
while (((Get-Date) - $t0).TotalSeconds -lt 60) {
    $drv = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" -ErrorAction SilentlyContinue
    $pnp = Get-PnpDevice -InstanceId $devId -ErrorAction SilentlyContinue
    if ($drv -and $drv.State -eq 'Running' -and $pnp -and $pnp.Status -eq 'OK' -and $pnp.Problem -eq 'CM_PROB_NONE') {
        $healthy = $true
        break
    }
    Start-Sleep -Seconds 2
}

if ($healthy) {
    $elapsed = [int]((Get-Date) - $t0).TotalSeconds
    Log "HEALTHY: Adreno 650 is Running and PnP status is OK (detected in ${elapsed}s). Maintaining Start=3."
    # Clear the dirty boot flag - this boot was successful!
    Remove-Item -LiteralPath $flag -Force -ErrorAction SilentlyContinue
    # Finalize registry Start=3 on disk
    Set-ItemProperty $svc Start 3 -Type DWord -ErrorAction SilentlyContinue
    try {
        $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true)
        $k.Flush(); $k.Close()
        Write-VolumeCache -DriveLetter C | Out-Null
    } catch {}
    Log "Cleared boot_in_progress.flag. GPU autostart permanently armed."
    exit 0
} else {
    Log "TIMEOUT: Adreno 650 failed to reach Running/OK within 60s."
    Log "Setting QCDX Start=4 to prevent boot loop."
    Set-ItemProperty $svc Start 4 -Type DWord -ErrorAction SilentlyContinue
    try {
        $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true)
        $k.Flush(); $k.Close()
        Write-VolumeCache -DriveLetter C | Out-Null
    } catch {}
    Remove-Item -LiteralPath $flag -Force -ErrorAction SilentlyContinue
    exit 2
}
