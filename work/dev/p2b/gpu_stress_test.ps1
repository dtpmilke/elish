$ErrorActionPreference = 'Stop'
'=== GPU D3D11 HARDWARE STRESS TEST (p2b) ==='
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public class GpuStress {
    [StructLayout(LayoutKind.Sequential)]
    public struct D3D11_TEXTURE2D_DESC {
        public uint Width, Height, MipLevels, ArraySize, Format;
        public uint SampleCount, SampleQuality, Usage, BindFlags, CPUAccessFlags, MiscFlags;
    }

    [DllImport("d3d11.dll")]
    static extern int D3D11CreateDevice(IntPtr a, int t, IntPtr s, uint f, uint[] l, uint n, uint v, out IntPtr d, out uint fl, out IntPtr c);

    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int CreateTexture2DDel(IntPtr dev, ref D3D11_TEXTURE2D_DESC desc, IntPtr initData, out IntPtr tex);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int CreateRTVDel(IntPtr dev, IntPtr res, IntPtr desc, out IntPtr rtv);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int GetDeviceRemovedReasonDel(IntPtr dev);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate void ClearRTVDel(IntPtr ctx, IntPtr rtv, float[] rgba);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate void CopyResourceDel(IntPtr ctx, IntPtr dst, IntPtr src);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate void FlushDel(IntPtr ctx);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate uint ReleaseDel(IntPtr unk);

    static T Vtbl<T>(IntPtr obj, int slot) {
        IntPtr vt = Marshal.ReadIntPtr(obj);
        IntPtr fn = Marshal.ReadIntPtr(vt, slot * IntPtr.Size);
        return Marshal.GetDelegateForFunctionPointer<T>(fn);
    }

    public static string Run(int iters) {
        IntPtr dev, ctx; uint fl;
        int hr = D3D11CreateDevice(IntPtr.Zero, 1, IntPtr.Zero, 0, new uint[]{0xc100,0xc000,0xb100,0xb000}, 4, 7, out dev, out fl, out ctx);
        if (hr != 0) return "FAIL_CREATE HR=0x" + hr.ToString("X8");

        var createTex = Vtbl<CreateTexture2DDel>(dev, 5);
        var createRtv = Vtbl<CreateRTVDel>(dev, 9);
        var getRemoved = Vtbl<GetDeviceRemovedReasonDel>(dev, 37);
        var clearRtv = Vtbl<ClearRTVDel>(ctx, 50);
        var copyRes = Vtbl<CopyResourceDel>(ctx, 47);
        var flush = Vtbl<FlushDel>(ctx, 111);

        var desc = new D3D11_TEXTURE2D_DESC {
            Width = 1024, Height = 1024, MipLevels = 1, ArraySize = 1,
            Format = 28, SampleCount = 1, SampleQuality = 0,
            Usage = 0, BindFlags = 0x28, CPUAccessFlags = 0, MiscFlags = 0
        };
        IntPtr tex1, tex2, rtv1;
        hr = createTex(dev, ref desc, IntPtr.Zero, out tex1);
        if (hr != 0) return "FAIL_TEX1 HR=0x" + hr.ToString("X8");
        hr = createTex(dev, ref desc, IntPtr.Zero, out tex2);
        if (hr != 0) return "FAIL_TEX2 HR=0x" + hr.ToString("X8");
        hr = createRtv(dev, tex1, IntPtr.Zero, out rtv1);
        if (hr != 0) return "FAIL_RTV HR=0x" + hr.ToString("X8");

        var sw = System.Diagnostics.Stopwatch.StartNew();
        for (int i = 0; i < iters; i++) {
            clearRtv(ctx, rtv1, new float[]{ (i % 10) / 10.0f, 0.2f, 0.8f, 1.0f });
            copyRes(ctx, tex2, tex1);
            if ((i % 20) == 0) flush(ctx);
        }
        flush(ctx);
        sw.Stop();

        int reason = getRemoved(dev);
        Vtbl<ReleaseDel>(rtv1, 2)(rtv1);
        Vtbl<ReleaseDel>(tex2, 2)(tex2);
        Vtbl<ReleaseDel>(tex1, 2)(tex1);
        Vtbl<ReleaseDel>(ctx, 2)(ctx);
        Vtbl<ReleaseDel>(dev, 2)(dev);
        return string.Format("PASS FL=0x{0:X4} iters={1} elapsed_ms={2} DeviceRemovedReason=0x{3:X8}", fl, iters, sw.ElapsedMilliseconds, reason);
    }
}
"@
[GpuStress]::Run(200)
'=== POST-TEST DWM & SYSTEM ERRORS ==='
Get-Process dwm, explorer | Select-Object ProcessName, Id, Responding, @{N='CPU_s';E={[math]::Round($_.CPU,1)}} | Format-Table -AutoSize
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue | Where-Object { $_.ProviderName -match 'Display|Dxgkrnl|Graphics|qcdx' -and $_.Level -le 3 }
if ($ev) { $ev | Select-Object TimeCreated, Id, ProviderName, Message | Format-List } else { 'ZERO GPU/DISPLAY ERRORS' }
