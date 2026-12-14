# Diagnostic script for Track A and Track B on elish tablet
$ip = "192.0.2.1"
$sshKey = "C:/elish-pc/secrets/elish_ed25519"

$remoteScript = @'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'

Write-Host "=================== [TRACK A: C: VOLUME & NTFS STATUS] ==================="
fsutil dirty query C:
try {
    Write-Host "Running Repair-Volume -DriveLetter C -Scan..."
    $scanRes = Repair-Volume -DriveLetter C -Scan
    Write-Host "Repair-Volume Scan Result: $scanRes"
} catch {
    Write-Host "Repair-Volume failed: $_"
}

Write-Host "`n=================== [TRACK A: SYSTEM (PID 4) TOP THREADS] ==================="
$p = Get-Process -Id 4 -EA SilentlyContinue
if ($p) {
    Write-Host "System (PID 4) Total CPU Seconds: $($p.CPU)"
    Write-Host "Total Threads: $($p.Threads.Count)"
    $p.Threads | Sort-Object TotalProcessorTime -Descending | Select-Object -First 15 Id, TotalProcessorTime, ThreadState, WaitReason | Format-Table -AutoSize
}

Write-Host "`n=================== [TRACK A: CIM WIN32_THREAD TOP CPU] ==================="
try {
    Get-CimInstance Win32_Thread | Where-Object ProcessId -eq 4 |
        Sort-Object KernelModeTime -Descending |
        Select-Object -First 15 Handle, ThreadState, ThreadStatus, StartAddress, KernelModeTime, UserModeTime |
        Format-Table -AutoSize
} catch {
    Write-Host "CIM Win32_Thread query failed: $_"
}

Write-Host "`n=================== [TRACK A: PROCESS CPU SUMMARY] ==================="
Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 Name, Id, Responding, CPU, @{N='WS_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}} | Format-Table -AutoSize

Write-Host "`n=================== [TRACK A: SCHEDULER & POWER POLICIES] ==================="
Write-Host "--- SCHEDPOLICY & SHORTSCHEDPOLICY ---"
powercfg /qh SCHEME_CURRENT SUB_PROCESSOR 93b8b6dc-0646-49ac-924f-de520c14ee80
powercfg /qh SCHEME_CURRENT SUB_PROCESSOR bae08b81-2d5e-4234-88f4-2217b1295e48

Write-Host "--- ALL SUB_PROCESSOR SETTINGS ---"
powercfg /qh SCHEME_CURRENT SUB_PROCESSOR

Write-Host "--- PEP / EPSS REGISTRY PARAMETERS ---"
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss\Parameters' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings' -EA SilentlyContinue | Format-List

Write-Host "`n=================== [TRACK B: DXKMD REGISTRY KEYS] ==================="
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' -EA SilentlyContinue | Format-List

Write-Host "`n=================== [TRACK B: QCDXKM8250.SYS FILE & SERVICE] ==================="
Get-FileHash 'C:\Windows\System32\drivers\qcdxkm8250.sys' -Algorithm SHA1
(Get-Item 'C:\Windows\System32\drivers\qcdxkm8250.sys').VersionInfo | Format-List
Get-Service QCDX -EA SilentlyContinue | Select-Object Name, Status, StartType | Format-List

Write-Host "`n=================== [TRACK B: RECENT GRAPHICS & SYSTEM EVENTS] ==================="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-60)} -EA SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Display|Dxg|Graphics|WHEA|Kernel-Power' -or $_.Id -in @(4101, 1002) } |
    Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message |
    Format-Table -AutoSize
'@

$b64 = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($remoteScript))
ssh -i $sshKey -o StrictHostKeyChecking=no -o ConnectTimeout=10 "user@$ip" "powershell -NoProfile -EncodedCommand $b64"
