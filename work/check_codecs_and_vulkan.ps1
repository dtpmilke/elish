# Search DriverStore for video or multimedia packages
$allDirs = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository" -Directory
$videoPackages = $allDirs | Where-Object { $_.Name -match 'video|media|venus|vid|codec|camera|mf' } | Select-Object -ExpandProperty Name
Write-Output "=== Matching packages in DriverStore ==="
$videoPackages

# Search for any dll with 'dec' or 'mft' or 'venus' in System32 or DriverStore
Write-Output "=== Searching for decoder DLLs ==="
$decFiles = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qc*" -Recurse -Filter "*dec*.dll" -ErrorAction SilentlyContinue | Select-Object FullName
$decFiles

# Check content of qcvk_icd_arm64x.json
$vkJson = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*\qcvk_icd_arm64x.json" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($vkJson) {
    Write-Output "=== Vulkan ICD JSON ==="
    Get-Content $vkJson.FullName
}

# Check Vulkan test using vulkan-1.dll if possible
$vkTest = @"
using System;
using System.Runtime.InteropServices;

public class VkTest {
    [DllImport("vulkan-1.dll", EntryPoint = "vkEnumerateInstanceExtensionProperties")]
    public static extern int vkEnumerateInstanceExtensionProperties(string layer, ref uint count, IntPtr props);

    [DllImport("vulkan-1.dll", EntryPoint = "vkCreateInstance")]
    public static extern int vkCreateInstance(IntPtr pCreateInfo, IntPtr pAllocator, out IntPtr pInstance);

    public static string Test() {
        try {
            uint count = 0;
            int res = vkEnumerateInstanceExtensionProperties(null, ref count, IntPtr.Zero);
            return "vkEnumerateInstanceExtensionProperties returned: " + res + ", extensions count: " + count;
        } catch (Exception ex) {
            return "Exception: " + ex.Message;
        }
    }
}
"@
Add-Type -TypeDefinition $vkTest -ErrorAction SilentlyContinue
Write-Output "=== Vulkan API Test ==="
try {
    Write-Output ([VkTest]::Test())
} catch {
    Write-Output "VkTest error: $_"
}
