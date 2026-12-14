# modeflip.ps1 - в интерактивной сессии: перечисляет режимы основного дисплея, переключает на альтернативный (CDS dynamic) и возвращает назад.
# Цель: вызвать DdiCommitVidPn/SetVidPnSourceAddress в qcdx и снять их статусы по kd. Лог: C:\elish\gpu\modeflip.log
$src = @'
using System;
using System.Runtime.InteropServices;
public static class MF {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
  public struct DEVMODE {
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmDeviceName;
    public ushort dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra;
    public uint dmFields;
    public int dmPositionX, dmPositionY; public uint dmDisplayOrientation, dmDisplayFixedOutput;
    public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string dmFormName;
    public ushort dmLogPixels;
    public uint dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency, dmICMMethod, dmICMIntent, dmMediaType, dmDitherType, dmReserved1, dmReserved2, dmPanningWidth, dmPanningHeight;
  }
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern bool EnumDisplaySettings(string dev, int mode, ref DEVMODE dm);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int ChangeDisplaySettingsEx(string dev, ref DEVMODE dm, IntPtr hwnd, uint flags, IntPtr lp);
  static DEVMODE New() { DEVMODE d = new DEVMODE(); d.dmSize = (ushort)Marshal.SizeOf(typeof(DEVMODE)); return d; }
  public static DEVMODE Current() { DEVMODE d = New(); EnumDisplaySettings(null, -1, ref d); return d; }
  public static string Fmt(DEVMODE d) { return d.dmPelsWidth + "x" + d.dmPelsHeight + "@" + d.dmDisplayFrequency + " bpp=" + d.dmBitsPerPel + " orient=" + d.dmDisplayOrientation; }
  public static System.Collections.Generic.List<DEVMODE> All() {
    var l = new System.Collections.Generic.List<DEVMODE>();
    for (int i = 0; ; i++) { DEVMODE d = New(); if (!EnumDisplaySettings(null, i, ref d)) break; l.Add(d); }
    return l;
  }
  public static int Apply(DEVMODE d) { d.dmFields = 0x80000 | 0x100000 | 0x400000; /* PELSWIDTH|PELSHEIGHT|DISPLAYFREQUENCY */ return ChangeDisplaySettingsEx(null, ref d, IntPtr.Zero, 0, IntPtr.Zero); }
}
'@
$logf = 'C:\elish\gpu\modeflip.log'
function Log($s) { Add-Content -Path $logf -Value ("$(Get-Date -f s) " + $s) }
Log "=== modeflip start (session=$([System.Diagnostics.Process]::GetCurrentProcess().SessionId)) ==="
Add-Type -TypeDefinition $src -Language CSharp
$cur = [MF]::Current()
Log ("current: " + [MF]::Fmt($cur))
$all = [MF]::All()
$u = $all | ForEach-Object { [MF]::Fmt($_) } | Sort-Object -Unique
Log ("modes offered (" + $u.Count + "): " + ($u -join ' ; '))
# альтернативный режим: то же разрешение с другой частотой, иначе другое разрешение
$alt = $all | Where-Object { $_.dmPelsWidth -eq $cur.dmPelsWidth -and $_.dmPelsHeight -eq $cur.dmPelsHeight -and $_.dmDisplayFrequency -ne $cur.dmDisplayFrequency } | Select-Object -First 1
if ($null -eq $alt) { $alt = $all | Where-Object { $_.dmPelsWidth -ne $cur.dmPelsWidth -or $_.dmPelsHeight -ne $cur.dmPelsHeight } | Select-Object -First 1 }
if ($null -eq $alt) { Log "нет альтернативного режима - переключение пропущено"; Log "=== modeflip done ==="; return }
Log ("switch to: " + [MF]::Fmt($alt))
$r1 = [MF]::Apply($alt); Log ("ChangeDisplaySettingsEx(alt) = $r1 (0 = DISP_CHANGE_SUCCESSFUL)")
Start-Sleep -Seconds 4
Log ("now: " + [MF]::Fmt([MF]::Current()))
$r2 = [MF]::Apply($cur); Log ("ChangeDisplaySettingsEx(back) = $r2")
Start-Sleep -Seconds 3
Log ("final: " + [MF]::Fmt([MF]::Current()))
Log "=== modeflip done ==="
