$ErrorActionPreference='SilentlyContinue'
'Start=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Name Start).Start
$d = Get-PnpDevice -InstanceId 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$d.Status + '|' + $d.Problem
'SIG=' + (Get-AuthenticodeSignature 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys').Status
'FILE=' + (Get-Item 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys').Length
'--- events ---'
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-PnP'; StartTime=(Get-Date).AddMinutes(-10)} |
  Select-Object -First 5 | ForEach-Object {
    $m = ($_.Message -split "`r?`n")[0]; if ($m.Length -gt 170) { $m = $m.Substring(0,170) }
    '{0:HH:mm:ss} EV{1} {2}' -f $_.TimeCreated, $_.Id, $m
  }
'--- gpu ---'
Get-PnpDevice -Class Display | Select-Object Status, FriendlyName, InstanceId | Format-Table -AutoSize
'done'
