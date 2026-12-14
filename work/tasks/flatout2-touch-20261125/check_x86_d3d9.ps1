$ErrorActionPreference = 'Continue'
Write-Output "=== Current device.cfg ==="
$cfg = 'C:\Games\FlatOut 2\Savegame\device.cfg'
if (Test-Path $cfg) {
    $b = [IO.File]::ReadAllBytes($cfg)
    for ($i = 0; $i -lt $b.Length; $i += 4) {
        $v = [BitConverter]::ToInt32($b, $i)
        if ($v -ne 0 -or ($i -ge 116 -and $i -le 168)) {
            Write-Output ("off {0,3}: {1} (0x{2:X8})" -f $i, $v, $v)
        }
    }
}
Write-Output "=== Enum D3D9 Modes via Direct3DCreate9 ==="
$cs = @"
using System;
using System.Runtime.InteropServices;
public class D3D9Check {
    [DllImport("d3d9.dll")] public static extern IntPtr Direct3DCreate9(uint sdkVersion);
}
"@
# Run 32-bit PowerShell to enumerate x86 D3D9 adapter & modes!
$x86code = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class D9 {
    [StructLayout(LayoutKind.Sequential)] public struct D3DDISPLAYMODE { public uint Width, Height, RefreshRate, Format; }
    [DllImport("d3d9.dll")] public static extern IntPtr Direct3DCreate9(uint sdk);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] public delegate uint GetAdapterModeCountDel(IntPtr p, uint adapter, uint fmt);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] public delegate int EnumAdapterModesDel(IntPtr p, uint adapter, uint fmt, uint mode, out D3DDISPLAYMODE dm);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)] public delegate uint ReleaseDel(IntPtr p);
    public static void Run() {
        IntPtr d3d = Direct3DCreate9(32);
        if (d3d == IntPtr.Zero) { Console.WriteLine("Direct3DCreate9=NULL"); return; }
        IntPtr vtbl = Marshal.ReadIntPtr(d3d);
        var getCnt = Marshal.GetDelegateForFunctionPointer<GetAdapterModeCountDel>(Marshal.ReadIntPtr(vtbl, 6 * 4));
        var enumMode = Marshal.GetDelegateForFunctionPointer<EnumAdapterModesDel>(Marshal.ReadIntPtr(vtbl, 7 * 4));
        var rel = Marshal.GetDelegateForFunctionPointer<ReleaseDel>(Marshal.ReadIntPtr(vtbl, 2 * 4));
        uint cnt = getCnt(d3d, 0, 22); // D3DFMT_X8R8G8B8 = 22
        Console.WriteLine("ModeCount(X8R8G8B8)=" + cnt);
        for (uint i = 0; i < cnt; i++) {
            D3DDISPLAYMODE dm;
            if (enumMode(d3d, 0, 22, i, out dm) == 0) {
                Console.WriteLine(string.Format("  [{0}] {1}x{2}@{3}", i, dm.Width, dm.Height, dm.RefreshRate));
            }
        }
        rel(d3d);
    }
}
"@
[D9]::Run()
'@
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($x86code))
& "$env:WINDIR\SysWOW64\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -EncodedCommand $enc
