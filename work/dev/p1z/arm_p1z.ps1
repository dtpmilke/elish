$ErrorActionPreference = 'Stop'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$svcSub = 'SYSTEM\CurrentControlSet\Services\QCDX'
$d = 'C:\elish\gpu'
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$SHA_P1Z = '0352412D26A1776DF4B10CB015860B98A1EA9A29'

function L($m) {
    $s = "$(Get-Date -f s) arm_p1z: $m"
    try { Add-Content -LiteralPath "$d\log.txt" $s -EA SilentlyContinue } catch {}
    Write-Output $s
}

L "=== ARM P1Z SUPERVISED BOOT ==="

# 1. Verify DriverStore has p1z
$curHash = (Get-FileHash -Algorithm SHA1 $sys).Hash.ToUpper()
if ($curHash -ne $SHA_P1Z) {
    throw "DriverStore mismatch: $curHash != $SHA_P1Z"
}
$sig = (Get-AuthenticodeSignature $sys).Status
if ($sig -ne 'Valid') {
    throw "DriverStore signature is not Valid ($sig)"
}
L "DriverStore verified p1z ($curHash) Signature=$sig"

# 2. Verify DxKMD Registry
$dxkmd = Get-ItemProperty -Path "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD" -ErrorAction Stop
if ($dxkmd.DDRHighestBankBit -ne 15) {
    throw "DxKMD DDRHighestBankBit is not 15 ($($dxkmd.DDRHighestBankBit))"
}
L "DxKMD verified: DDRHighestBankBit=15, UBWCEnable=$($dxkmd.UBWCEnable), GmemSize=$($dxkmd.GmemSize)"

# 3. Check Watchdog Task
$task = Get-ScheduledTask -TaskName elish-gpu-wd -EA SilentlyContinue
if (-not $task -or $task.State -eq 'Disabled') {
    throw "Watchdog task elish-gpu-wd missing or disabled!"
}
L "Watchdog task elish-gpu-wd verified (State=$($task.State))"

# 4. Clean Stale Markers
foreach ($f in 'armed', 'gpu-ok', 'autostart.once') {
    $p = "$d\$f"
    if (Test-Path $p) {
        Remove-Item $p -Force
        L "Removed stale marker $f"
    }
}

# 5. Ensure GPU device enabled
$dev = Get-PnpDevice -EA SilentlyContinue | Where-Object { $_.InstanceId -like '*DEV_253A*' -and $_.Status -ne 'Unknown' } | Select-Object -First 1
if (-not $dev) {
    throw "Target GPU device not found!"
}
pnputil /enable-device "$($dev.InstanceId)" | Out-Null
L "GPU device $($dev.InstanceId) enabled"

# 6. Set Marker for Watchdog
Set-Content -LiteralPath "$d\autostart.once" (Get-Date -f s)
L "autostart.once created"

# 7. Set Start=3 in try/catch with automatic rollback on error
try {
    Set-ItemProperty $svc Start 3 -Type DWord
    $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true)
    $k.Flush()
    $k.Close()
    Write-VolumeCache -DriveLetter C | Out-Null

    $s = (Get-ItemProperty $svc).Start
    if ($s -ne 3) {
        throw "Readback Start is not 3 ($s)"
    }
    L "ARM SUCCESS: QCDX Start=3 verified on disk"
    L "REBOOT_SCHEDULED (shutdown /r /t 2)"
    cmd.exe /c 'shutdown.exe /r /t 2 /c "elish p1z autostart" 2>&1' | Out-Null
}
catch {
    L "ARM FAILED: $($_.Exception.Message) - Rolling back to Start=4"
    Set-ItemProperty $svc Start 4 -Type DWord
    try { Write-VolumeCache -DriveLetter C | Out-Null } catch {}
    Remove-Item "$d\autostart.once" -EA SilentlyContinue
    throw
}
