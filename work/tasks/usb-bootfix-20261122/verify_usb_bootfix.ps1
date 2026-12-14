$ErrorActionPreference = 'Continue'
Write-Output ("SYS_TIME=" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Output ("UPTIME_SEC=" + [math]::Round([Environment]::TickCount64 / 1000.0, 1))

try {
    $startOpts = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control' -Name SystemStartOptions -EA Stop).SystemStartOptions
    Write-Output ("START_OPTIONS=" + $startOpts)
} catch {
    Write-Output "START_OPTIONS=ERR"
}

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
Get-Service QCDX, elishusb, elishbat, elishbl, sshd, elishlink -EA SilentlyContinue |
    Select-Object Name, Status, StartType |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- DISPLAY ---"
Get-PnpDevice -EA SilentlyContinue |
    Where-Object { $_.Class -eq 'Display' -or $_.FriendlyName -match 'Adreno|Basic' } |
    Select-Object Status, Problem, FriendlyName, InstanceId |
    Format-Table -AutoSize | Out-String | Write-Output

$drvPath = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
if (Test-Path $drvPath) {
    $h = (Get-FileHash $drvPath -Algorithm SHA1).Hash
    Write-Output ("QCDX_SHA1=" + $h)
} else {
    Write-Output "QCDX_SHA1=MISSING"
}

Write-Output "--- RECENT SYSTEM EVENTS (Kernel-Power / BugCheck / Ntfs) ---"
$ev = Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    ProviderName = @('Microsoft-Windows-Kernel-Power', 'BugCheck', 'Microsoft-Windows-Ntfs', 'Ntfs')
} -MaxEvents 5 -EA SilentlyContinue
foreach ($e in $ev) {
    $msg = ($e.Message -replace '\r?\n', ' ') -replace '\s+', ' '
    if ($msg.Length -gt 140) { $msg = $msg.Substring(0, 140) }
    Write-Output ("{0:yyyy-MM-dd HH:mm:ss} | {1} ({2}) | {3}" -f $e.TimeCreated, $e.ProviderName, $e.Id, $msg)
}
Write-Output "VERIFY_DONE"
