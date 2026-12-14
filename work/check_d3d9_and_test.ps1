$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

# 1. Test UseD3D8to9=0 (native SysWOW64 d3d8.dll)
Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

$gIni = "$vcDir\scripts\global.ini"
(Get-Content $gIni -Raw) -replace 'UseD3D8to9=1', 'UseD3D8to9=0' | Set-Content $gIni -NoNewline

$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 6

$actSpy = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_vc.ps1'
Register-ScheduledTask -TaskName 'spy_vc' -Action $actSpy -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_vc'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'spy_vc' -Confirm:$false -EA SilentlyContinue | Out-Null

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
Write-Host "=== Test UseD3D8to9=0 ==="
if ($p) {
    Write-Host "GTA: PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)'"
} else {
    Write-Host "GTA: NOT RUNNING"
}
if (Test-Path C:\elish\vc_windows.txt) { Get-Content C:\elish\vc_windows.txt }

# 2. Check if SilentPatchVC.ini has anything about resolution or windowed mode
Write-Host "=== SilentPatchVC.ini (non-comment lines) ==="
Get-Content "$vcDir\scripts\SilentPatchVC.ini" | Where-Object { $_ -and -not $_.TrimStart().StartsWith(';') }

# 3. Check what D3D9 modes are exposed in x86 (32-bit) process!
$d3dProbe = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
public class D3D9Probe {
    [DllImport("d3d9.dll")] public static extern IntPtr Direct3DCreate9(uint sdkVersion);
    [StructLayout(LayoutKind.Sequential)] public struct D3DDISPLAYMODE { public uint W, H, Refresh, Format; }
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate uint GetAdapterModeCountDel(IntPtr pThis, uint adapter, uint fmt);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int EnumAdapterModesDel(IntPtr pThis, uint adapter, uint fmt, uint mode, out D3DDISPLAYMODE dm);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate int GetAdapterDisplayModeDel(IntPtr pThis, uint adapter, out D3DDISPLAYMODE dm);
    public static List<string> Run() {
        var res = new List<string>();
        IntPtr d3d = Direct3DCreate9(32);
        res.Add("Direct3DCreate9(32) = 0x" + d3d.ToString("X"));
        if (d3d == IntPtr.Zero) return res;
        IntPtr vtbl = Marshal.ReadIntPtr(d3d);
        var getCnt = Marshal.GetDelegateForFunctionPointer<GetAdapterModeCountDel>(Marshal.ReadIntPtr(vtbl, 6 * IntPtr.Size));
        var enumM = Marshal.GetDelegateForFunctionPointer<EnumAdapterModesDel>(Marshal.ReadIntPtr(vtbl, 7 * IntPtr.Size));
        var getCur = Marshal.GetDelegateForFunctionPointer<GetAdapterDisplayModeDel>(Marshal.ReadIntPtr(vtbl, 8 * IntPtr.Size));
        D3DDISPLAYMODE cur;
        int hr = getCur(d3d, 0, out cur);
        res.Add(string.Format("CurrentMode hr=0x{0:X}: {1}x{2}@{3} fmt={4}", hr, cur.W, cur.H, cur.Refresh, cur.Format));
        uint cnt = getCnt(d3d, 0, 22); // D3DFMT_X8R8G8B8 = 22
        res.Add("ModeCount(X8R8G8B8=22) = " + cnt);
        var modes = new HashSet<string>();
        for (uint i = 0; i < cnt && i < 200; i++) {
            D3DDISPLAYMODE dm;
            if (enumM(d3d, 0, 22, i, out dm) == 0) modes.Add(dm.W + "x" + dm.H + "@" + dm.Refresh);
        }
        var sorted = new List<string>(modes); sorted.Sort();
        res.Add("Modes: " + string.Join(", ", sorted));
        return res;
    }
}
"@
[D3D9Probe]::Run() | Set-Content -Encoding UTF8 C:\elish\d3d9_probe.txt
'@
[IO.File]::WriteAllText("C:\elish\d3d9_probe.ps1", $d3dProbe, [Text.Encoding]::UTF8)
$actP = New-ScheduledTaskAction -Execute 'C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\d3d9_probe.ps1'
Register-ScheduledTask -TaskName 'd3d9_probe' -Action $actP -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'd3d9_probe'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'd3d9_probe' -Confirm:$false -EA SilentlyContinue | Out-Null

Write-Host "=== D3D9 x86 Probe ==="
if (Test-Path C:\elish\d3d9_probe.txt) { Get-Content C:\elish\d3d9_probe.txt }
