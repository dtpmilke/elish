$ErrorActionPreference = 'Continue'
Write-Output ("SYS_TIME=" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Output ("UPTIME_SEC=" + [math]::Round([Environment]::TickCount64 / 1000.0, 1))

try {
    $startOpts = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control' -Name SystemStartOptions -EA Stop).SystemStartOptions
    Write-Output ("START_OPTIONS=" + $startOpts)
} catch {
    Write-Output "START_OPTIONS=ERR"
}

Write-Output "--- ACTIVE IPV4 ---"
Get-NetIPAddress -AddressFamily IPv4 -EA SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    Select-Object InterfaceAlias, IPAddress, PrefixLength, AddressState |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- QCOM0597 ---"
Get-PnpDevice -InstanceId 'ACPI\QCOM0597\0' -EA SilentlyContinue |
    Select-Object Status, Problem, ProblemDescription, InstanceId |
    Format-List | Out-String | Write-Output
try {
    $cf = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0' -Name ConfigFlags -EA Stop).ConfigFlags
    Write-Output ("QCOM0597_ConfigFlags=" + $cf)
} catch {
    Write-Output "QCOM0597_ConfigFlags=ERR"
}

Write-Output "--- SERVICES ---"
Get-Service QCDX, sshd, elishusb, elishbat, elishbl, elishlink -EA SilentlyContinue |
    Select-Object Name, Status, StartType |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- DISPLAY PNP & DRIVER ---"
Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.Class -eq 'Display' -or $_.FriendlyName -match 'Adreno|Basic' } |
    Select-Object Status, Problem, FriendlyName, InstanceId |
    Format-Table -AutoSize | Out-String | Write-Output

$drvPath = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
if (Test-Path $drvPath) {
    $h = (Get-FileHash $drvPath -Algorithm SHA1).Hash
    $sig = (Get-AuthenticodeSignature $drvPath).Status
    Write-Output ("QCDX_SHA1=" + $h + " SIG=" + $sig)
} else {
    Write-Output "QCDX_SHA1=MISSING"
}

Write-Output "--- REGISTRY DxKMD ---"
$dxRoot = 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD'
if (Test-Path $dxRoot) {
    Get-ItemProperty $dxRoot -EA SilentlyContinue | Format-List | Out-String | Write-Output
    Get-ChildItem $dxRoot -Recurse -EA SilentlyContinue | ForEach-Object {
        Write-Output ("KEY: " + $_.Name)
        Get-ItemProperty $_.PSPath -EA SilentlyContinue | Format-List | Out-String | Write-Output
    }
} else {
    Write-Output "DxKMD=MISSING"
}

Write-Output "--- REGISTRY GraphicsDrivers TDR ---"
$gdPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
Get-ItemProperty $gdPath -EA SilentlyContinue |
    Select-Object TdrDelay, TdrDdiDelay, TdrLimitCount, TdrLevel, DxgKrnlVersion |
    Format-List | Out-String | Write-Output

Write-Output "--- PROCESSES ---"
$names = @('dwm', 'explorer', 'sihost', 'ShellExperienceHost', 'StartMenuExperienceHost', 'MsMpEng', 'TiWorker')
Get-Process -Name $names -EA SilentlyContinue |
    Select-Object Name, Id, Responding, @{N='CPU';E={[math]::Round($_.CPU, 2)}}, @{N='WS_MB';E={[math]::Round($_.WorkingSet64 / 1MB, 1)}} |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- FSUTIL DIRTY C: ---"
try {
    $dirtyOut = (& fsutil dirty query C: 2>&1 | Out-String).Trim()
    Write-Output $dirtyOut
} catch {
    Write-Output ("FSUTIL_ERR=" + $_.Exception.Message)
}

Write-Output "--- NVTBB.LOG TAIL 10 ---"
if (Test-Path 'C:\Windows\nvtbb.log') {
    Get-Content 'C:\Windows\nvtbb.log' -Tail 10 -EA SilentlyContinue | Out-String | Write-Output
} else {
    Write-Output "nvtbb.log=MISSING"
}

Write-Output "--- ELISHBL.LOG TAIL 10 ---"
if (Test-Path 'C:\Windows\elishbl.log') {
    Get-Content 'C:\Windows\elishbl.log' -Tail 10 -EA SilentlyContinue | Out-String | Write-Output
} else {
    Write-Output "elishbl.log=MISSING"
}

$since = (Get-Date).AddMinutes(-10)
Write-Output "--- SYSTEM EVENTS (LAST 10 MIN) ---"
$sysEv = Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    StartTime = $since
    ProviderName = @('Ntfs', 'Microsoft-Windows-Ntfs', 'Display', 'DxgKrnl', 'Microsoft-Windows-DxgKrnl', 'Microsoft-Windows-Kernel-Power', 'Service Control Manager')
} -MaxEvents 10 -EA SilentlyContinue
foreach ($e in $sysEv) {
    $msg = ($e.Message -replace '\r?\n', ' ') -replace '\s+', ' '
    if ($msg.Length -gt 140) { $msg = $msg.Substring(0, 140) }
    Write-Output ("{0:yyyy-MM-dd HH:mm:ss} | {1} ({2}) | {3}" -f $e.TimeCreated, $e.ProviderName, $e.Id, $msg)
}

Write-Output "--- APPLICATION EVENTS (LAST 10 MIN) ---"
$appEv = Get-WinEvent -FilterHashtable @{
    LogName = 'Application'
    StartTime = $since
    ProviderName = @('Application Hang', 'Application Error', 'Chkdsk')
} -MaxEvents 10 -EA SilentlyContinue
foreach ($e in $appEv) {
    $msg = ($e.Message -replace '\r?\n', ' ') -replace '\s+', ' '
    if ($msg.Length -gt 140) { $msg = $msg.Substring(0, 140) }
    Write-Output ("{0:yyyy-MM-dd HH:mm:ss} | {1} ({2}) | {3}" -f $e.TimeCreated, $e.ProviderName, $e.Id, $msg)
}

Write-Output "LIVE_DIAG_STEP2_DONE"
