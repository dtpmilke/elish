$ErrorActionPreference = 'Continue'
Write-Output "== qcdxkm8250.sys copies"
$root = 'C:\Windows\System32\DriverStore\FileRepository'
Get-ChildItem -Path $root -Recurse -Filter 'qcdxkm8250.sys' -ErrorAction SilentlyContinue |
    ForEach-Object {
        $h = (Get-FileHash -Algorithm SHA1 -Path $_.FullName).Hash.Substring(0,8)
        "{0}  {1,8}  {2:yyyy-MM-dd HH:mm}  {3}" -f $h, $_.Length, $_.LastWriteTime, $_.FullName
    }
Write-Output "== system32 copy"
if (Test-Path 'C:\Windows\System32\drivers\qcdxkm8250.sys') {
    $f = Get-Item 'C:\Windows\System32\drivers\qcdxkm8250.sys'
    $h = (Get-FileHash -Algorithm SHA1 -Path $f.FullName).Hash.Substring(0,8)
    "{0}  {1,8}  {2:yyyy-MM-dd HH:mm}  {3}" -f $h, $f.Length, $f.LastWriteTime, $f.FullName
} else { Write-Output "no system32 copy" }
Write-Output "== service key"
$svc = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\qcdxkm8250' -ErrorAction SilentlyContinue
if ($svc) {
    "ImagePath={0}" -f $svc.ImagePath
    "Start={0}" -f $svc.Start
} else { Write-Output "no service key" }
Write-Output "== device state"
Get-PnpDevice -InstanceId 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0' -ErrorAction SilentlyContinue |
    Select-Object -Property Status, Class, FriendlyName, Problem, InstanceId | Format-List
Write-Output "== uptime"
(Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Output "PROBE-DONE"
