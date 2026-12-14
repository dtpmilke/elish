$ErrorActionPreference = 'Continue'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$SHA_P1Z = '0352412D26A1776DF4B10CB015860B98A1EA9A29'

Write-Output "=== P1Z HARDWARE TEST START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

# 1. Verify p1z in DriverStore
$curHash = (Get-FileHash -Algorithm SHA1 $sys).Hash.ToUpper()
Write-Output "DriverStore SHA1: $curHash"
if ($curHash -ne $SHA_P1Z) {
    Write-Output "FATAL: DriverStore does not match p1z ($curHash != $SHA_P1Z)"
    exit 2
}
$sig = (Get-AuthenticodeSignature $sys).Status
Write-Output "DriverStore Signature: $sig"
if ($sig -ne 'Valid') {
    Write-Output "FATAL: DriverStore signature is not Valid ($sig)"
    exit 2
}

# 2. Verify DxKMD Registry Keys
$dxkmd = Get-ItemProperty -Path "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD" -ErrorAction SilentlyContinue
Write-Output "DxKMD DDRHighestBankBit = $($dxkmd.DDRHighestBankBit) (Expected: 15)"
Write-Output "DxKMD UBWCEnable = $($dxkmd.UBWCEnable)"
Write-Output "DxKMD GmemSize = $($dxkmd.GmemSize) (Expected: 1179648 / 0x120000)"

# 3. Locate Active GPU Device
$dev = (Get-PnpDevice -EA SilentlyContinue | Where-Object { $_.InstanceId -like '*DEV_253A*' -and $_.Status -ne 'Unknown' } | Select-Object -First 1)
if (-not $dev) {
    Write-Output "FATAL: Active GPU device not found!"
    exit 2
}
Write-Output "Target Device: $($dev.InstanceId) Initial Status=$($dev.Status) Problem=$($dev.Problem)"

$timeBefore = Get-Date

# 4. Arm and Restart Device with strict try/finally for Start=4
Write-Output "Arming QCDX Start=3 and restarting device..."
try {
    Set-ItemProperty $svc Start 3 -Type DWord
    pnputil /enable-device "$($dev.InstanceId)" | Out-Null
    pnputil /restart-device "$($dev.InstanceId)" | Out-String | Write-Output
}
finally {
    Set-ItemProperty $svc Start 4 -Type DWord
    try { Write-VolumeCache -DriveLetter C | Out-Null } catch {}
    Write-Output "Quiescence restored: QCDX Start = $((Get-ItemProperty $svc).Start)"
}

Write-Output "Waiting 12 seconds for driver hardware initialization..."
Start-Sleep -Seconds 12

# 5. Check Device and Driver Status
$devAfter = Get-PnpDevice -InstanceId $dev.InstanceId
Write-Output "Target Device Status: $($devAfter.Status)"
Write-Output "Target Device Problem: $($devAfter.Problem)"

$drvAfter = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" -ErrorAction SilentlyContinue
if ($drvAfter) {
    Write-Output "QCDX Driver State: $($drvAfter.State), Status: $($drvAfter.Status)"
} else {
    Write-Output "QCDX Driver CIM instance not found"
}

# 6. Check System Event Logs since test start
Write-Output "=== SYSTEM EVENT LOGS ==="
$events = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$timeBefore} -ErrorAction SilentlyContinue
if ($events) {
    foreach ($ev in $events | Select-Object -First 20) {
        Write-Output "[$($ev.TimeCreated.ToString('HH:mm:ss'))] Provider=$($ev.ProviderName) Id=$($ev.Id) Level=$($ev.LevelDisplayName) : $($ev.Message.Trim())"
    }
} else {
    Write-Output "No new System events logged during test window."
}

# 7. Check D3D11 Draw Test if device is OK
if ($devAfter.Status -eq 'OK') {
    Write-Output "Device reported OK! Running d3d11-draw-arm64.exe..."
    $exePath = "C:\elish\gpu\d3d11-draw-arm64.exe"
    if (Test-Path $exePath) {
        $p = Start-Process -FilePath $exePath -ArgumentList "4096" -Wait -PassThru -NoNewWindow
        Write-Output "d3d11-draw ExitCode = $($p.ExitCode)"
        if (Test-Path "C:\elish\gpu\d3d11-draw.log") {
            Write-Output "d3d11-draw.log:"
            Get-Content "C:\elish\gpu\d3d11-draw.log" -Tail 15 | Write-Output
        }
    }
}

# 8. Capture Screen
Write-Output "Capturing screen via shot.ps1..."
if (Test-Path "C:\elish\gpu\shot.ps1") {
    & powershell.exe -ExecutionPolicy Bypass -File "C:\elish\gpu\shot.ps1"
    if (Test-Path "C:\elish\gpu\shot.log") {
        Get-Content "C:\elish\gpu\shot.log" -Tail 5 | Write-Output
    }
}

Write-Output "=== P1Z HARDWARE TEST COMPLETE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
