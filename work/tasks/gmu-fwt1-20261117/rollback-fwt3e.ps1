$ErrorActionPreference = 'Stop'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$store = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$target = Join-Path $store 'qcdxkm8250.sys'
$service = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
if ($service.State -ne 'Stopped' -or (Get-ItemProperty $root).Start -ne 4 -or
    (Test-Path "$root\StartOverride") -or (Test-Path 'C:\elish\gpu\armed')) { throw 'Not quiescent' }
$source = 'C:\elish\pkg\fwt3e-p1x.sys'
if ((Get-FileHash $source -Algorithm SHA1).Hash -ne '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931') { throw 'Wrong p1x source' }
if ((Get-AuthenticodeSignature $source).Status -ne 'Valid') { throw 'Invalid p1x signature' }
if ((Get-FileHash 'C:\elish\pkg\fwt3e-switch.ps1' -Algorithm SHA256).Hash -ne 'C113F4ED8FF8B10AE50D95DAEF99C2D6AB01EFD68562E5046780129A73F0A944') { throw 'Wrong switch script' }
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 'C:\elish\pkg\fwt3e-switch.ps1'))) -Mode Rollback -Source $source
if ((Get-FileHash $target -Algorithm SHA1).Hash -ne '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931') { throw 'Rollback readback failed' }
$batteryPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
$guard = (Get-ItemProperty $batteryPath).Guard
"BATTERY_GUARD_BEFORE=$guard"
if ($guard -eq 1) {
    Set-ItemProperty $batteryPath Guard 0 -Type DWord
    $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Services\elishbat', $true)
    try { $key.Flush() } finally { $key.Close() }
    if ((Get-ItemProperty $batteryPath).Guard -ne 0) { throw 'Guard readback failed' }
    'BATTERY_GUARD_RESET=0'
}
Write-VolumeCache -DriveLetter C | Out-Null
'ROLLBACK_VERIFIED_START4_FLUSH_OK'
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'SHUTDOWN_SCHEDULED'
