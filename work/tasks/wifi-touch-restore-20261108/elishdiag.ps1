$ErrorActionPreference = 'Continue'
$cands = @((Join-Path $env:PUBLIC 'elishdiag.txt'), (Join-Path $env:TEMP 'elishdiag.txt'), 'C:\Windows\Temp\elishdiag.txt')
$out = $null
foreach ($c in $cands) {
    try { 'probe' | Out-File -FilePath $c -Encoding utf8 -ErrorAction Stop; $out = $c; break } catch { }
}
if (-not $out) { exit 1 }
function W($t) { $t | Out-File -FilePath $out -Append -Width 500 -Encoding utf8 }
"=== ELSH DIAG $(Get-Date -Format o)" | Out-File -FilePath $out -Encoding utf8
try {
    W "=== WHOAMI"
    W ((whoami /groups 2>&1 | Out-String))
    W "=== BOOT/OS"
    W ((Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,LastBootUpTime | Format-List | Out-String))
    W "=== DEVICES NOT OK"
    W ((Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' } | Select-Object Status,Class,FriendlyName,InstanceId,Problem | Format-Table -AutoSize | Out-String -Width 500))
    W "=== INTERESTING DEVICES"
    W ((Get-PnpDevice | Where-Object { $_.FriendlyName -match 'Novatek|touch|Wireless|WLAN|Wi-Fi|GPIO|TrEE|Bluetooth|PCI|Qualcomm' } | Select-Object Status,Class,FriendlyName,InstanceId,Problem | Format-Table -AutoSize | Out-String -Width 500))
    W "=== PNPUTIL PROBLEM DEVICES"
    W ((pnputil /enum-devices /problem 2>&1 | Out-String))
    W "=== SERVICES"
    W ((Get-CimInstance Win32_Service | Where-Object { $_.Name -match 'qcgpio|TrEE|elish|wlan|WlanSvc|EventLog' } | Select-Object Name,State,StartMode,PathName | Format-Table -AutoSize | Out-String -Width 500))
    W "=== REG START/OVERRIDE"
    foreach ($s in @('qcgpio_i','QcTrEE_i','elishpcie','elishnt','qcwlan','WlanSvc')) {
        $p = "HKLM:\SYSTEM\CurrentControlSet\Services\$s"
        if (Test-Path $p) {
            $st = (Get-ItemProperty $p -ErrorAction SilentlyContinue).Start
            $so = (Get-ItemProperty "$p\StartOverride" -ErrorAction SilentlyContinue).'0'
            W ("{0}: Start={1} StartOverride={2}" -f $s, $st, $so)
        } else { W "$s : service key missing" }
    }
    W "=== WLAN"
    W ((netsh wlan show interfaces 2>&1 | Out-String))
    W ((netsh wlan show drivers 2>&1 | Out-String))
    W ((Get-NetAdapter -ErrorAction SilentlyContinue | Select-Object Name,InterfaceDescription,Status,LinkSpeed | Format-Table -AutoSize | Out-String))
    W "=== HID / INPUT"
    W ((Get-PnpDevice -Class Mouse,HIDClass,Keyboard -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName,InstanceId,Problem | Format-Table -AutoSize | Out-String -Width 500))
    W "=== RECENT SYSTEM ERRORS"
    try {
        W ((Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-1)} -ErrorAction Stop |
            Where-Object { $_.LevelDisplayName -in @('Error','Warning','Critical') } |
            Select-Object TimeCreated,ProviderName,Id,LevelDisplayName,Message | Format-List | Out-String -Width 500))
    } catch { W "no recent system events: $($_.Exception.Message)" }
    W "=== EVENTLOG FILE"
    W ((Get-Item 'C:\Windows\System32\winevt\Logs\System.evtx' | Select-Object Length,LastWriteTime | Format-List | Out-String))
} catch {
    W "FATAL: $($_.Exception.Message)"
}
W "=== DONE"
Start-Sleep -Seconds 8
