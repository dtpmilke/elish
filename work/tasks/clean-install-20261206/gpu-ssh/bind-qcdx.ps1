$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') { throw 'Expected the EL tablet.' }
$hardware = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250'
$target = "$hardware&REV_011E\0"
$matches = @(Get-PnpDevice -Class Display -PresentOnly | Where-Object InstanceId -like "$hardware*")
if ($matches.Count -ne 1 -or $matches[0].InstanceId -ne $target -or $matches[0].Status -ne 'OK') {
    throw 'Expected exactly one started GPU0 display device.'
}
$enum = Get-ItemProperty -LiteralPath "HKLM:\SYSTEM\CurrentControlSet\Enum\$target"
if ($enum.Service -ne 'BasicDisplay') { throw 'GPU0 is no longer on the expected BasicDisplay fallback.' }
foreach ($number in 0,1) {
    $mmu = "ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\$number"
    $status = (Get-PnpDeviceProperty -InstanceId $mmu -KeyName DEVPKEY_Device_ProblemCode).Data
    if ($status -ne 0) { throw "MMU$number has problem $status." }
}
$gfx = Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters\SubsystemLoad\GFXSUC'
if ($gfx.MemoryReservation -ne 0x1000 -or $gfx.MemoryAlignment -ne 0x1000 -or ('{0:X8}' -f $gfx.MemoryAddress) -ne '86820000') {
    throw 'The verified GFXSUC resource settings are absent.'
}
$base = Join-Path $env:SystemRoot 'System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$expected = [ordered]@{
    'qcdx8250.inf' = 'CAD36AD14550C78994918AE4551FD7ADF4C5F7A1F7DA9EA9F034406C9B76C064'
    'qcdx8250.cat' = '31E6C9ED6A13F150E02719F1478EDD383990A7773A2E89FD5F26C56EF824AA89'
    'qcdxkm8250.sys' = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
    'qcdxkmsuc8280.mbn' = 'F6051BC3858D712FE1D707CD919B99AB363FB8512C5218384B129A3F2786405F'
}
foreach ($entry in $expected.GetEnumerator()) {
    if ((Get-FileHash -LiteralPath (Join-Path $base $entry.Key)).Hash -ne $entry.Value) {
        throw "Unexpected QCDX package file: $($entry.Key)"
    }
}
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ElishGpuBinding {
    [DllImport("newdev.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    public static extern bool UpdateDriverForPlugAndPlayDevicesW(
        IntPtr parent, string hardwareId, string infPath, uint flags,
        [MarshalAs(UnmanagedType.Bool)] out bool restart);
}
'@
$restart = $false
$flags = [uint32]5 # INSTALLFLAG_FORCE | INSTALLFLAG_NONINTERACTIVE
$inf = Join-Path $base 'qcdx8250.inf'
$ok = [ElishGpuBinding]::UpdateDriverForPlugAndPlayDevicesW([IntPtr]::Zero,$hardware,$inf,$flags,[ref]$restart)
$status = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
"QCDX_BOUND=$ok RESTART_REQUIRED=$restart"
if (-not $ok) { 'QCDX_BIND_ERROR=0x{0:X8} {1}' -f $status,([ComponentModel.Win32Exception]::new($status).Message) }
& pnputil.exe /enum-devices /instanceid $target /drivers
