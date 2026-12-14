$ErrorActionPreference = 'Continue'
$out = 'C:\elish\api_caps_res.txt'
"Start $(Get-Date)" | Out-File $out -Encoding utf8
if (Test-Path 'C:\elish\test_graphics_capabilities.ps1') {
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\elish\test_graphics_capabilities.ps1' 2>&1 | Out-String | Add-Content $out
}
# Check D3D11 Feature Level + OpenGL via WinForms Control
$cs = @"
using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class ApiProbe {
    [DllImport("d3d11.dll")] public static extern int D3D11CreateDevice(
        IntPtr pAdapter, int DriverType, IntPtr Software, uint Flags,
        uint[] pFeatureLevels, uint FeatureLevels, uint SDKVersion,
        out IntPtr ppDevice, out uint pFeatureLevel, out IntPtr ppImmediateContext);
    [DllImport("opengl32.dll")] public static extern IntPtr wglCreateContext(IntPtr hdc);
    [DllImport("opengl32.dll")] public static extern bool wglMakeCurrent(IntPtr hdc, IntPtr hglrc);
    [DllImport("opengl32.dll")] public static extern bool wglDeleteContext(IntPtr hglrc);
    [DllImport("opengl32.dll")] public static extern IntPtr glGetString(uint name);
    [DllImport("gdi32.dll")] public static extern int ChoosePixelFormat(IntPtr hdc, ref PFD pfd);
    [DllImport("gdi32.dll")] public static extern bool SetPixelFormat(IntPtr hdc, int fmt, ref PFD pfd);
    [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr hWnd, IntPtr hDC);
    [StructLayout(LayoutKind.Sequential)] public struct PFD {
        public ushort nSize, nVersion; public uint dwFlags;
        public byte iPixelType, cColorBits, cRedBits, cRedShift, cGreenBits, cGreenShift, cBlueBits, cBlueShift, cAlphaBits, cAlphaShift, cAccumBits, cAccumRedBits, cAccumGreenBits, cAccumBlueBits, cAccumAlphaBits, cDepthBits, cStencilBits, cAuxBuffers, iLayerType, bReserved;
        public uint dwLayerMask, dwVisibleMask, dwDamageMask;
    }
    public static string TestAll() {
        string d11 = "";
        uint[] lvls = new uint[] { 0xc100, 0xc000, 0xb100, 0xb000, 0xa100, 0xa000 };
        IntPtr dev, ctx; uint fl;
        int hr = D3D11CreateDevice(IntPtr.Zero, 1, IntPtr.Zero, 0, lvls, (uint)lvls.Length, 7, out dev, out fl, out ctx);
        d11 = "D3D11 hr=0x" + hr.ToString("X8") + " FL=0x" + fl.ToString("X4");
        if (ctx != IntPtr.Zero) Marshal.Release(ctx);
        if (dev != IntPtr.Zero) Marshal.Release(dev);

        string gl = "";
        using (Form f = new Form()) {
            f.Show(); Application.DoEvents();
            IntPtr hdc = GetDC(f.Handle);
            PFD pfd = new PFD();
            pfd.nSize = (ushort)Marshal.SizeOf(typeof(PFD)); pfd.nVersion = 1;
            pfd.dwFlags = 4 | 0x20 | 1; pfd.iPixelType = 0; pfd.cColorBits = 24; pfd.cDepthBits = 24;
            int pf = ChoosePixelFormat(hdc, ref pfd);
            bool sp = SetPixelFormat(hdc, pf, ref pfd);
            IntPtr rc = wglCreateContext(hdc);
            if (rc == IntPtr.Zero) {
                gl = "pf=" + pf + " sp=" + sp + " wglCreateContext err=" + Marshal.GetLastWin32Error();
            } else {
                wglMakeCurrent(hdc, rc);
                gl = "Vendor=" + Marshal.PtrToStringAnsi(glGetString(0x1F00))
                   + " | Renderer=" + Marshal.PtrToStringAnsi(glGetString(0x1F01))
                   + " | Ver=" + Marshal.PtrToStringAnsi(glGetString(0x1F02));
                wglMakeCurrent(IntPtr.Zero, IntPtr.Zero);
                wglDeleteContext(rc);
            }
            ReleaseDC(f.Handle, hdc);
        }
        return d11 + "\r\n" + gl;
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Windows.Forms
[ApiProbe]::TestAll() | Add-Content $out
