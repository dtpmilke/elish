$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class WinEnum2 {
 [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr p);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
 [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 public delegate bool EnumProc(IntPtr h, IntPtr p);
}
'@
$rows = [Collections.Generic.List[object]]::new()
$cb = [WinEnum2+EnumProc]{ param($h,$p) if ([WinEnum2]::IsWindowVisible($h)) { $procId=0; [WinEnum2]::GetWindowThreadProcessId($h,[ref]$procId) | Out-Null; $t=New-Object Text.StringBuilder 256; $c=New-Object Text.StringBuilder 256; [WinEnum2]::GetWindowText($h,$t,$t.Capacity) | Out-Null; [WinEnum2]::GetClassName($h,$c,$c.Capacity) | Out-Null; if ($t.Length -gt 0 -or $c.ToString() -match 'Direct|Game|Speed|DWM') { $proc=Get-Process -Id $procId -ErrorAction SilentlyContinue; $rows.Add([pscustomobject]@{HWND=$h;PID=$procId;Name=$proc.ProcessName;Title=$t.ToString();Class=$c.ToString()}) | Out-Null } }; return $true }
[WinEnum2]::EnumWindows($cb,[IntPtr]::Zero) | Out-Null
$rows | Format-Table -AutoSize
'VISIBLE_WINDOWS_OK'
