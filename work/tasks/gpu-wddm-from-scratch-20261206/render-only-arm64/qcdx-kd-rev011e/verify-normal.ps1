$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'EL') { throw 'Unexpected target' }
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
if ($boot -lt [datetime]'2026-12-07T17:01:00') { throw 'A normal reboot has not been observed' }
$current = & bcdedit /enum '{current}' /v | Out-String
if ($LASTEXITCODE -ne 0 -or $current -match '(?im)^debug\s+yes\s*$' -or
    $current -match 'Elish QCDX REV_011E one-shot') { throw 'Current loader is not the normal one' }
Add-Type -Name KdInfo -Namespace Elish -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("ntdll.dll")]
public static extern int NtQuerySystemInformation(int info, byte[] result, uint size, out uint used);
'@
$state = [byte[]]::new(2)
[uint32]$used = 0
if ([Elish.KdInfo]::NtQuerySystemInformation(35, $state, 2, [ref]$used) -ne 0 -or
    $state[0] -ne 0 -or $state[1] -ne 1) { throw 'Kernel debugging is still enabled' }
$gpu = Get-PnpDevice -Class Display -PresentOnly | Where-Object InstanceId -like '*QCOM*'
if (!$gpu -or $gpu.InstanceId -notmatch 'REV_011E') { throw 'Expected GPU0 revision is absent' }
"NORMAL_BOOT=$($boot.ToString('o'))"
'KERNEL_DEBUG_DISABLED'
"GPU0=$($gpu.InstanceId) PROBLEM=$($gpu.Problem)"

