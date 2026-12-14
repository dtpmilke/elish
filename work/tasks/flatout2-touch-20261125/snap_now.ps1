$ErrorActionPreference = 'Continue'
$p = Get-Process FlatOut2 -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $p) { "Not running" | Out-File C:\elish\snap_now.txt; exit }
"PID=$($p.Id) Responding=$($p.Responding) CPU=$($p.CPU) Title='$($p.MainWindowTitle)'" | Out-File C:\elish\snap_now.txt
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type -TypeDefinition @"
using System; using System.Drawing; using System.Drawing.Imaging; using System.Runtime.InteropServices; using System.Windows.Forms;
public class Sc {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static void Cap(string p) {
        SetProcessDPIAware();
        var b = Screen.PrimaryScreen.Bounds;
        using (var bmp = new Bitmap(b.Width, b.Height)) {
            using (var g = Graphics.FromImage(bmp)) g.CopyFromScreen(b.Location, Point.Empty, b.Size);
            bmp.Save(p, ImageFormat.Png);
        }
    }
}
"@ -ReferencedAssemblies System.Drawing, System.Windows.Forms
[Sc]::Cap('C:\elish\snap_now.png')
