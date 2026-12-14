$ErrorActionPreference = 'Continue'
Write-Host "=== 1. Kernel-Power / BugCheck / WHEA events (last 2 hours) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-2)} -MaxEvents 80 -EA SilentlyContinue |
    Where-Object { $_.Id -in 41, 1001, 6008, 18, 19, 20, 219 -or $_.ProviderName -match 'BugCheck|WER|WHEA|Ucm|Urs|qcusb|qcpmic|USBXHCI' } |
    Select-Object -First 15 |
    ForEach-Object {
        Write-Host "$($_.TimeCreated) [$($_.ProviderName) #$($_.Id)] $($_.Message.Substring(0,[Math]::Min(300,$_.Message.Length)))"
    }

Write-Host "=== 2. Minidumps & LiveKernelReports ==="
Get-ChildItem C:\Windows\Minidump, C:\Windows\LiveKernelReports -Recurse -File -EA SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object FullName, Length, LastWriteTime -First 10 | Format-Table -AutoSize

Write-Host "=== 3. Check USBXHCI & URS0.USB0 registry / filter drivers ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST" /s 2>&1 | Select-Object -First 35
Write-Host "--- URS0.FUNCTION ---"
reg query "HKLM\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&FUNCTION" /s 2>&1 | Select-Object -First 25

Write-Host "=== 4. Check QCOM257D & QCOM2582 in DeviceClasses ==="
Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses" -EA SilentlyContinue | ForEach-Object {
    $cls = $_.PSChildName
    Get-ChildItem $_.PSPath -EA SilentlyContinue | Where-Object { $_.PSChildName -match 'QCOM257D|QCOM2582|QCOM0597' } | ForEach-Object {
        Write-Host "$cls -> $($_.PSChildName)"
    }
}
