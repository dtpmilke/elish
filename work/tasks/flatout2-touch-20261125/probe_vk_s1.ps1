$ErrorActionPreference = 'Continue'
$cs = @"
using System;
using System.Runtime.InteropServices;
public class VkTest {
    [DllImport("vulkan-1.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern int vkCreateInstance(ref VkInstanceCreateInfo pCreateInfo, IntPtr pAllocator, out IntPtr pInstance);
    [DllImport("vulkan-1.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern int vkEnumeratePhysicalDevices(IntPtr instance, ref uint count, IntPtr[] devs);
    [DllImport("vulkan-1.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern void vkGetPhysicalDeviceProperties(IntPtr dev, byte[] props);
    [DllImport("vulkan-1.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern void vkDestroyInstance(IntPtr instance, IntPtr pAlloc);
    [StructLayout(LayoutKind.Sequential)] public struct VkAppInfo { public int sType; public IntPtr pNext, appName; public uint appVer; public IntPtr engName; public uint engVer, apiVer; }
    [StructLayout(LayoutKind.Sequential)] public struct VkInstanceCreateInfo { public int sType; public IntPtr pNext; public uint flags; public IntPtr pAppInfo; public uint lc; public IntPtr ppL; public uint ec; public IntPtr ppE; }
    public static string Run() {
        VkAppInfo app = new VkAppInfo(); app.sType = 0; app.apiVer = (1 << 22) | (2 << 12);
        IntPtr pApp = Marshal.AllocHGlobal(Marshal.SizeOf(app));
        Marshal.StructureToPtr(app, pApp, false);
        VkInstanceCreateInfo ci = new VkInstanceCreateInfo(); ci.sType = 1; ci.pAppInfo = pApp;
        IntPtr inst;
        int r = vkCreateInstance(ref ci, IntPtr.Zero, out inst);
        if (r != 0) return "vkCreateInstance err=" + r;
        uint cnt = 0;
        vkEnumeratePhysicalDevices(inst, ref cnt, null);
        IntPtr[] devs = new IntPtr[cnt];
        if (cnt > 0) vkEnumeratePhysicalDevices(inst, ref cnt, devs);
        string names = "";
        for (int i = 0; i < cnt; i++) {
            byte[] p = new byte[1024];
            vkGetPhysicalDeviceProperties(devs[i], p);
            uint api = BitConverter.ToUInt32(p, 0);
            uint devType = BitConverter.ToUInt32(p, 16);
            string nm = System.Text.Encoding.ASCII.GetString(p, 20, 256).TrimEnd('\0');
            names += string.Format("[{0}: {1} type={2} api={3}.{4}] ", i, nm, devType, api >> 22, (api >> 12) & 0x3FF);
        }
        vkDestroyInstance(inst, IntPtr.Zero);
        return "Vulkan count=" + cnt + " " + names;
    }
}
"@
Add-Type -TypeDefinition $cs
[VkTest]::Run() | Out-File 'C:\elish\vk_caps.txt' -Encoding utf8
