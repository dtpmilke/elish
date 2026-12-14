$ErrorActionPreference = 'Continue'
$out = 'C:\elish\gfx_caps.txt'
"=== test_graphics_capabilities.ps1 if exists ===" | Out-File $out -Encoding utf8
if (Test-Path 'C:\elish\test_graphics_capabilities.ps1') {
    Get-Content 'C:\elish\test_graphics_capabilities.ps1' -TotalCount 40 | Add-Content $out
}
$cs = @"
using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;
public class GlProbe {
    [DllImport("opengl32.dll")] public static extern IntPtr wglCreateContext(IntPtr hdc);
    [DllImport("opengl32.dll")] public static extern bool wglMakeCurrent(IntPtr hdc, IntPtr hglrc);
    [DllImport("opengl32.dll")] public static extern bool wglDeleteContext(IntPtr hglrc);
    [DllImport("opengl32.dll")] public static extern IntPtr glGetString(uint name);
    [DllImport("gdi32.dll")] public static extern int ChoosePixelFormat(IntPtr hdc, ref PIXELFORMATDESCRIPTOR pfd);
    [DllImport("gdi32.dll")] public static extern bool SetPixelFormat(IntPtr hdc, int fmt, ref PIXELFORMATDESCRIPTOR pfd);
    [StructLayout(LayoutKind.Sequential)] public struct PIXELFORMATDESCRIPTOR {
        public ushort nSize, nVersion; public uint dwFlags;
        public byte iPixelType, cColorBits, cRedBits, cRedShift, cGreenBits, cGreenShift, cBlueBits, cBlueShift, cAlphaBits, cAlphaShift, cAccumBits, cAccumRedBits, cAccumGreenBits, cAccumBlueBits, cAccumAlphaBits, cDepthBits, cStencilBits, cAuxBuffers, iLayerType, bReserved;
        public uint dwLayerMask, dwVisibleMask, dwDamageMask;
    }
    public static string Probe() {
        using (Form f = new Form()) {
            f.Show();
            using (var g = f.CreateGraphics()) {
                IntPtr hdc = g.GetHdc();
                var pfd = new PIXELFORMATDESCRIPTOR();
                pfd.nSize = (ushort)Marshal.SizeOf(typeof(PIXELFORMATDESCRIPTOR));
                pfd.nVersion = 1;
                pfd.dwFlags = 0x25; // PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER
                pfd.iPixelType = 0; pfd.cColorBits = 32; pfd.cDepthBits = 24;
                int pf = ChoosePixelFormat(hdc, ref pfd);
                SetPixelFormat(hdc, pf, ref pfd);
                IntPtr rc = wglCreateContext(hdc);
                if (rc == IntPtr.Zero) return "wglCreateContext failed";
                wglMakeCurrent(hdc, rc);
                string vend = Marshal.PtrToStringAnsi(glGetString(0x1F00));
                string rend = Marshal.PtrToStringAnsi(glGetString(0x1F01));
                string ver  = Marshal.PtrToStringAnsi(glGetString(0x1F02));
                wglMakeCurrent(IntPtr.Zero, IntPtr.Zero);
                wglDeleteContext(rc);
                g.ReleaseHdc(hdc);
                return "GL Vendor=" + vend + " | Renderer=" + rend + " | Version=" + ver;
            }
        }
    }
}
"@
Add-Type -TypeDefinition $cs -ReferencedAssemblies System.Windows.Forms, System.Drawing
"OpenGL: $([GlProbe]::Probe())" | Add-Content $out
Get-Item 'C:\Games\dxredist\*','C:\Windows\System32\d3dcompiler*' -ErrorAction SilentlyContinue | Select-Object -First 10 Name | Out-String | Add-Content $out
