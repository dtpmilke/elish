# Check registry entries in 0002 and 0003 for Vulkan and OpenCL
$reg0002 = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002"
Write-Output "=== 0002 Vulkan & OpenCL registry properties ==="
$reg0002.PSObject.Properties | Where-Object { $_.Name -match 'Vulkan|OpenCL|DriverStore|OpenGL' } | Select-Object Name, Value

# Check Vulkan Physical Devices via C#
$code = @"
using System;
using System.Runtime.InteropServices;

public class GpuCapsCheck {
    [DllImport("vulkan-1.dll")]
    public static extern int vkCreateInstance(ref VkInstanceCreateInfo pCreateInfo, IntPtr pAllocator, out IntPtr pInstance);

    [DllImport("vulkan-1.dll")]
    public static extern int vkEnumeratePhysicalDevices(IntPtr instance, ref uint pPhysicalDeviceCount, IntPtr[] pPhysicalDevices);

    [DllImport("vulkan-1.dll")]
    public static extern void vkGetPhysicalDeviceProperties(IntPtr physicalDevice, out VkPhysicalDeviceProperties pProperties);

    [DllImport("vulkan-1.dll")]
    public static extern void vkDestroyInstance(IntPtr instance, IntPtr pAllocator);

    [StructLayout(LayoutKind.Sequential)]
    public struct VkApplicationInfo {
        public int sType;
        public IntPtr pNext;
        public string pApplicationName;
        public uint applicationVersion;
        public string pEngineName;
        public uint engineVersion;
        public uint apiVersion;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct VkInstanceCreateInfo {
        public int sType;
        public IntPtr pNext;
        public uint flags;
        public IntPtr pApplicationInfo;
        public uint enabledLayerCount;
        public IntPtr ppEnabledLayerNames;
        public uint enabledExtensionCount;
        public IntPtr ppEnabledExtensionNames;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    public struct VkPhysicalDeviceProperties {
        public uint apiVersion;
        public uint driverVersion;
        public uint vendorID;
        public uint deviceID;
        public int deviceType;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)]
        public string deviceName;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 16)]
        public byte[] pipelineCacheUUID;
        public uint limits; // truncated for test
    }

    public static string TestVulkanDevice() {
        try {
            VkApplicationInfo appInfo = new VkApplicationInfo();
            appInfo.sType = 0; // VK_STRUCTURE_TYPE_APPLICATION_INFO
            appInfo.apiVersion = (1 << 22) | (2 << 12); // Vulkan 1.2

            IntPtr appInfoPtr = Marshal.AllocHGlobal(Marshal.SizeOf(appInfo));
            Marshal.StructureToPtr(appInfo, appInfoPtr, false);

            VkInstanceCreateInfo createInfo = new VkInstanceCreateInfo();
            createInfo.sType = 1; // VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO
            createInfo.pApplicationInfo = appInfoPtr;

            IntPtr instance;
            int res = vkCreateInstance(ref createInfo, IntPtr.Zero, out instance);
            Marshal.FreeHGlobal(appInfoPtr);

            if (res != 0) return "vkCreateInstance failed with code: " + res;

            uint devCount = 0;
            res = vkEnumeratePhysicalDevices(instance, ref devCount, null);
            if (res != 0 || devCount == 0) {
                vkDestroyInstance(instance, IntPtr.Zero);
                return "vkEnumeratePhysicalDevices returned " + devCount + " devices (res=" + res + ")";
            }

            IntPtr[] devices = new IntPtr[devCount];
            vkEnumeratePhysicalDevices(instance, ref devCount, devices);

            string devDetails = "";
            for (int i = 0; i < devCount; i++) {
                VkPhysicalDeviceProperties props;
                vkGetPhysicalDeviceProperties(devices[i], out props);
                devDetails += string.Format("Device {0}: {1} (Vendor: 0x{2:X4}, Device: 0x{3:X4}, Vulkan API: {4}.{5}.{6})\n",
                    i, props.deviceName, props.vendorID, props.deviceID,
                    props.apiVersion >> 22, (props.apiVersion >> 12) & 0x3ff, props.apiVersion & 0xfff);
            }

            vkDestroyInstance(instance, IntPtr.Zero);
            return devDetails;
        } catch (Exception ex) {
            return "Vulkan exception: " + ex.ToString();
        }
    }
}
"@

Add-Type -TypeDefinition $code -ErrorAction SilentlyContinue
Write-Output "=== Testing Vulkan Physical Devices ==="
[GpuCapsCheck]::TestVulkanDevice()
