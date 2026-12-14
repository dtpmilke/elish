$ErrorActionPreference = 'Continue'
$out = New-Object System.Collections.Generic.List[string]
foreach ($n in @('QCDX','qcdxkm8250')) {
    $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$n"
    if (Test-Path $k) {
        $p = Get-ItemProperty $k
        $out.Add("== $n : Start=$($p.Start) Type=$($p.Type) ImagePath=$($p.ImagePath)")
    } else { $out.Add("== $n : key absent") }
}
$out.Add("== device")
$d = Get-PnpDevice -InstanceId 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0' -ErrorAction SilentlyContinue
if ($d) {
    $out.Add("Status=$($d.Status) Problem=$($d.Problem) ProblemCode=$([int]$d.Problem)")
    $out.Add("Service=" + (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_Service' -ErrorAction SilentlyContinue).Data)
    $out.Add("DriverVersion=" + (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_DriverVersion' -ErrorAction SilentlyContinue).Data)
}
$out.Add("== driverstore inf")
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -Filter 'qcdx*inf*' -ErrorAction SilentlyContinue | ForEach-Object { $out.Add($_.Name) }
$out.Add("QCDX-PROBE-DONE")
$out | Out-File -FilePath 'C:\elish\pkg\probe_qcdx.txt' -Encoding UTF8
Write-Output 'ok'
