#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64' -or (Get-VMComPort -VM $vm -Number 1).Path -ne '\\.\pipe\ElishA6xxSmoke') {
    throw 'Unexpected VM or debug pipe.'
}
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class LabComputeHandle
{
    [DllImport("computecore.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    public static extern int HcsOpenComputeSystem(string id, UInt32 access, out IntPtr handle);

    [DllImport("computecore.dll", ExactSpelling = true)]
    public static extern void HcsCloseComputeSystem(IntPtr handle);

    [DllImport("vmdevicehost.dll", ExactSpelling = true)]
    public static extern int HdvInitializeDeviceHost(IntPtr handle, out IntPtr deviceHost);

    [DllImport("vmdevicehost.dll", ExactSpelling = true)]
    public static extern int HdvTeardownDeviceHost(IntPtr deviceHost);
}
'@
$handle = [IntPtr]::Zero
$genericAll = [uint32]0x10000000
$status = [LabComputeHandle]::HcsOpenComputeSystem($vm.Id.ToString(), $genericAll, [ref]$handle)
try {
    $log = Join-Path $PSScriptRoot 'lab-hcs-handle.log'
    'HcsOpenComputeSystem(GENERIC_ALL)=0x{0:X8}' -f $status |
        Set-Content -LiteralPath $log
    if ($status -eq 0) {
        $deviceHost = [IntPtr]::Zero
        $hostStatus = [LabComputeHandle]::HdvInitializeDeviceHost($handle, [ref]$deviceHost)
        'HdvInitializeDeviceHost=0x{0:X8}' -f $hostStatus | Add-Content -LiteralPath $log
        if ($deviceHost -ne [IntPtr]::Zero) {
            $closeStatus = [LabComputeHandle]::HdvTeardownDeviceHost($deviceHost)
            'HdvTeardownDeviceHost=0x{0:X8}' -f $closeStatus | Add-Content -LiteralPath $log
        }
    }
} finally {
    if ($handle -ne [IntPtr]::Zero) { [LabComputeHandle]::HcsCloseComputeSystem($handle) }
}
