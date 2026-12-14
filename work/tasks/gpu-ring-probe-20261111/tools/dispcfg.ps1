# dispcfg.ps1 - QueryDisplayConfig (все пути и активные): адаптер LUID, source/target ID, технология выхода, имя монитора. Лог: C:\elish\gpu\dispcfg.log
# Запускать в ИНТЕРАКТИВНОЙ сессии (задача планировщика от пользователя, LogonType Interactive) - см. dispcfgtask.ps1
$src = @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class DC {
  [DllImport("user32.dll")] static extern int GetDisplayConfigBufferSizes(uint flags, out uint np, out uint nm);
  [DllImport("user32.dll")] static extern int QueryDisplayConfig(uint flags, ref uint np, byte[] paths, ref uint nm, byte[] modes, IntPtr topo);
  [DllImport("user32.dll")] static extern int DisplayConfigGetDeviceInfo(byte[] pkt);
  static string Tech(uint t) { switch (t) { case 0xFFFFFFFF: return "OTHER"; case 0: return "HD15"; case 4: return "DVI"; case 5: return "HDMI"; case 6: return "LVDS"; case 8: return "D_JPN"; case 9: return "SDI"; case 10: return "DISPLAYPORT_EXTERNAL"; case 11: return "DISPLAYPORT_EMBEDDED"; case 12: return "UDI_EXTERNAL"; case 13: return "UDI_EMBEDDED"; case 14: return "SDTVDONGLE"; case 15: return "MIRACAST"; case 0x80000000: return "INTERNAL"; default: return "tech" + t; } }
  public static string[] Dump(uint flags, string label) {
    var r = new System.Collections.Generic.List<string>();
    uint np, nm; int hr = GetDisplayConfigBufferSizes(flags, out np, out nm);
    r.Add(label + ": GetDisplayConfigBufferSizes hr=" + hr + " paths=" + np + " modes=" + nm);
    if (hr != 0) return r.ToArray();
    byte[] paths = new byte[np * 72]; byte[] modes = new byte[nm * 64];
    hr = QueryDisplayConfig(flags, ref np, paths, ref nm, modes, IntPtr.Zero);
    r.Add(label + ": QueryDisplayConfig hr=" + hr + " paths=" + np + " modes=" + nm);
    if (hr != 0) return r.ToArray();
    for (int i = 0; i < np; i++) {
      int o = i * 72;
      long sLuid = BitConverter.ToInt64(paths, o); uint sId = BitConverter.ToUInt32(paths, o + 8);
      long tLuid = BitConverter.ToInt64(paths, o + 20); uint tId = BitConverter.ToUInt32(paths, o + 28);
      uint tech = BitConverter.ToUInt32(paths, o + 36); uint avail = BitConverter.ToUInt32(paths, o + 60); uint pflags = BitConverter.ToUInt32(paths, o + 68);
      uint rn = BitConverter.ToUInt32(paths, o + 48), rd = BitConverter.ToUInt32(paths, o + 52);
      string name = "";
      byte[] p = new byte[420]; BitConverter.GetBytes((uint)2).CopyTo(p, 0); BitConverter.GetBytes((uint)420).CopyTo(p, 4); BitConverter.GetBytes(tLuid).CopyTo(p, 8); BitConverter.GetBytes(tId).CopyTo(p, 16);
      if (DisplayConfigGetDeviceInfo(p) == 0) name = Encoding.Unicode.GetString(p, 36, 128).Split('\0')[0];
      r.Add(label + " path#" + i + ": srcLUID=0x" + sLuid.ToString("X") + " srcId=" + sId + " | tgtLUID=0x" + tLuid.ToString("X") + " tgtId=" + tId + " tech=" + Tech(tech) + " avail=" + avail + " flags=0x" + pflags.ToString("X") + " refresh=" + rn + "/" + rd + " monitor='" + name + "'");
    }
    return r.ToArray();
  }
}
'@
$logf = 'C:\elish\gpu\dispcfg.log'
function Log($s) { $l = "$(Get-Date -f s) $s"; Add-Content -Path $logf -Value $l }
Log "=== dispcfg start (user=$env:USERNAME session=$([System.Diagnostics.Process]::GetCurrentProcess().SessionId)) ==="
Add-Type -TypeDefinition $src -Language CSharp
foreach ($x in @(@(2, 'ACTIVE'), @(1, 'ALL'))) { try { [DC]::Dump([uint32]$x[0], $x[1]) | ForEach-Object { Log $_ } } catch { Log ("EXC " + $x[1] + ": " + $_.Exception.Message) } }
Get-CimInstance Win32_VideoController | ForEach-Object { Log ("VideoController: " + $_.Name + " | status=" + $_.Status + " | res=" + $_.CurrentHorizontalResolution + "x" + $_.CurrentVerticalResolution + " | PNP=" + $_.PNPDeviceID) }
Log "=== dispcfg done ==="
