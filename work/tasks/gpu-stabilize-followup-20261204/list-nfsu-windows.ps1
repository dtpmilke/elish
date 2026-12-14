$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$game = Get-Process -Id 6004 -ErrorAction Stop
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class WinEnum {
 [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr p);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
 [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
 public delegate bool EnumProc(IntPtr h, IntPtr p);
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L,T,R,B; }
}
'@
$rows = [Collections.Generic.List[object]]::new()
$cb = [WinEnum+EnumProc]{ param($h,$p) $procId=0; [WinEnum]::GetWindowThreadProcessId($h,[ref]$procId) | Out-Null; if ($procId -eq $game.Id) { $t=New-Object Text.StringBuilder 256; $c=New-Object Text.StringBuilder 256; $r=New-Object WinEnum+RECT; [WinEnum]::GetWindowText($h,$t,$t.Capacity) | Out-Null; [WinEnum]::GetClassName($h,$c,$c.Capacity) | Out-Null; [WinEnum]::GetWindowRect($h,[ref]$r) | Out-Null; $rows.Add([pscustomobject]@{HWND=$h;Visible=[WinEnum]::IsWindowVisible($h);Title=$t.ToString();Class=$c.ToString();Rect=('{0},{1},{2},{3}' -f $r.L,$r.T,$r.R,$r.B)}) | Out-Null }; return $true }
[WinEnum]::EnumWindows($cb,[IntPtr]::Zero) | Out-Null
$rows | Format-List
'NFSU_WINDOWS_OK'
