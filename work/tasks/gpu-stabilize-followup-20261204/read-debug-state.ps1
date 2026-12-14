$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class ElishKernelDebugState {
  [DllImport("ntdll.dll")]
  public static extern int NtQuerySystemInformation(int infoClass, [Out] byte[] buffer, uint size, out uint returned);
}
'@
$data = New-Object byte[] 2
[uint32]$returned = 0
$status = [ElishKernelDebugState]::NtQuerySystemInformation(35, $data, $data.Length, [ref]$returned)
if ($status -ne 0 -or $returned -ne 2) { throw ('Unexpected debugger status 0x{0:x8}, length {1}' -f $status,$returned) }
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
"KERNEL_DEBUGGER_ENABLED=$([bool]$data[0]) KERNEL_DEBUGGER_NOT_PRESENT=$([bool]$data[1]) LAST_BOOT=$($boot.ToString('o'))"
