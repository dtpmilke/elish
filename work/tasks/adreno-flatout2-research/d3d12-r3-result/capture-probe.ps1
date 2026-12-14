param([int]$ProbePid,[string]$WindowHex)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class ProbeScreen {
    [StructLayout(LayoutKind.Sequential)] public struct Point { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L,T,R,B; }
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h,out Rect r);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h,ref Point p);
    [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(Point p);
}
'@
$null = [ProbeScreen]::SetProcessDPIAware()
$h = [IntPtr]::new([Convert]::ToInt64($WindowHex,16))
$r = [ProbeScreen+Rect]::new()
$p = [ProbeScreen+Point]::new()
$owner = [uint32]0
$null = [ProbeScreen]::GetWindowThreadProcessId($h,[ref]$owner)
if ($owner -ne $ProbePid -or [ProbeScreen]::GetForegroundWindow() -ne $h -or
    ![ProbeScreen]::GetClientRect($h,[ref]$r) -or ![ProbeScreen]::ClientToScreen($h,[ref]$p)) {
    throw "Unexpected render HWND (owner=$owner, foreground=$([ProbeScreen]::GetForegroundWindow()))"
}
if ($r.R -ne 1280 -or $r.B -ne 800) { throw "Unexpected client size $($r.R)x$($r.B)" }
$a = [ProbeScreen+Point]@{X=$p.X+8;Y=$p.Y+8}
$b = [ProbeScreen+Point]@{X=$p.X+640;Y=$p.Y+400}
if ([ProbeScreen]::WindowFromPoint($a) -ne $h -or [ProbeScreen]::WindowFromPoint($b) -ne $h) { throw 'Occluded before capture' }
"CAPTURE_BEGIN HWND=$h OWNER=$owner X=$($p.X) Y=$($p.Y)"
$image = [Drawing.Bitmap]::new(1280,800)
try {
    $g = [Drawing.Graphics]::FromImage($image)
    try { $g.CopyFromScreen($p.X,$p.Y,0,0,$image.Size) } finally { $g.Dispose() }
    if ([ProbeScreen]::GetForegroundWindow() -ne $h -or [ProbeScreen]::WindowFromPoint($a) -ne $h -or
        [ProbeScreen]::WindowFromPoint($b) -ne $h) { throw 'Occluded during capture' }
    $image.Save("$PSScriptRoot\screen.png",[Drawing.Imaging.ImageFormat]::Png)
    $corner = $image.GetPixel(8,8).ToArgb() -band 0xffffff
    $center = $image.GetPixel(640,400).ToArgb() -band 0xffffff
    'SCREEN_RGB={0:X6},{1:X6}' -f $corner,$center
    if ($corner -eq 0xe02040 -and $center -eq 0xffffff) { 'SCREEN_MATCH=YES' }
} finally { $image.Dispose() }
