# startshot2.ps1 (2026-11-16, E1dc) - ИДЕМПОТЕНТНЫЙ снимок открытого «Пуска». Запуск без аргументов: itask.ps1 -Script startshot2.ps1
# Порядок: Esc (закрыть «Пуск», если открыт) -> 1.5 с -> Win -> 4 с -> проверка окна переднего плана -> снимок -> Esc.
# Пишет C:\elish\gpu\shots\start-<HHmmss>.png и копию C:\elish\gpu\start-last.png; лог C:\elish\gpu\startshot2.log
# (в логе: имя файла, класс/заголовок окна переднего плана, число различных цветов по сетке - чёрный кадр даёт 1-2). Только PNG/лог.
$logf = 'C:\elish\gpu\startshot2.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
try {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  Add-Type -TypeDefinition @'
using System; using System.Text; using System.Runtime.InteropServices;
public static class KB2 {
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  public static void Key(byte vk) { keybd_event(vk, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(80); keybd_event(vk, 0, 2, UIntPtr.Zero); }
  public static string Fg() { IntPtr h = GetForegroundWindow(); var c = new StringBuilder(256); var t = new StringBuilder(256);
    GetClassName(h, c, 256); GetWindowText(h, t, 256); return c.ToString() + " | " + t.ToString(); }
}
'@
  [void][KB2]::SetProcessDPIAware()
  $name = 'start-' + (Get-Date -f HHmmss)
  New-Item -ItemType Directory -Path 'C:\elish\gpu\shots' -Force | Out-Null
  Log ("[$name] fg-before: " + [KB2]::Fg())
  [KB2]::Key(0x1B); Start-Sleep -Milliseconds 1500
  [KB2]::Key(0x5B); Start-Sleep -Seconds 4
  $fg = [KB2]::Fg()
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($b.X, $b.Y, 0, 0, $bmp.Size); $g.Dispose()
  $step = 64; $vals = @{}
  for ($y = 0; $y -lt $bmp.Height; $y += $step) { for ($x = 0; $x -lt $bmp.Width; $x += $step) { $vals[$bmp.GetPixel($x, $y).ToArgb()] = 1 } }
  $bmp.Save("C:\elish\gpu\shots\$name.png", [System.Drawing.Imaging.ImageFormat]::Png)
  Copy-Item "C:\elish\gpu\shots\$name.png" 'C:\elish\gpu\start-last.png' -Force
  $bmp.Dispose()
  [KB2]::Key(0x1B)
  Log ("[$name] saved " + $b.Width + "x" + $b.Height + " colors=" + $vals.Count + " fg-open: " + $fg)
} catch { Log ("EXC: " + $_.Exception.Message) }
