# setup_vulkan_opencl.ps1
$qcdxDir = (Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*\qcdx8250.inf").DirectoryName

Write-Output "Found driver store directory: $qcdxDir"

# 1. Register Vulkan ICD
$vkJsonPath = Join-Path $qcdxDir "qcvk_icd_arm64x.json"
if (Test-Path $vkJsonPath) {
    Write-Output "Registering Vulkan ICD: $vkJsonPath"
    $vkKeys = @(
        "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers",
        "HKLM:\SOFTWARE\WOW6432Node\Khronos\Vulkan\Drivers"
    )
    foreach ($k in $vkKeys) {
        if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
        Set-ItemProperty -Path $k -Name $vkJsonPath -Value 0 -Type DWord -Force
    }
}

# 2. Register OpenCL Vendor
$clDllPath = Join-Path $qcdxDir "OpenCL_adreno.dll"
if (Test-Path $clDllPath) {
    Write-Output "Registering OpenCL Vendor: $clDllPath"
    $clKeys = @(
        "HKLM:\SOFTWARE\Khronos\OpenCL\Vendors",
        "HKLM:\SOFTWARE\WOW6432Node\Khronos\OpenCL\Vendors"
    )
    foreach ($k in $clKeys) {
        if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
        Set-ItemProperty -Path $k -Name $clDllPath -Value 0 -Type DWord -Force
    }
}

# 3. Test OpenCL via C# PInvoke
$clCode = @"
using System;
using System.Runtime.InteropServices;
using System.Text;

public class ClCheck {
    [DllImport("OpenCL.dll")]
    public static extern int clGetPlatformIDs(uint num_entries, IntPtr[] platforms, out uint num_platforms);

    [DllImport("OpenCL.dll")]
    public static extern int clGetPlatformInfo(IntPtr platform, uint param_name, UIntPtr param_value_size, StringBuilder param_value, out UIntPtr param_value_size_ret);

    public static string TestOpenCL() {
        try {
            uint numPlatforms;
            int err = clGetPlatformIDs(0, null, out numPlatforms);
            if (err != 0 || numPlatforms == 0) return "clGetPlatformIDs err=" + err + ", count=" + numPlatforms;

            IntPtr[] platforms = new IntPtr[numPlatforms];
            clGetPlatformIDs(numPlatforms, platforms, out numPlatforms);

            string info = "Found " + numPlatforms + " OpenCL platform(s):\n";
            for (int i = 0; i < numPlatforms; i++) {
                StringBuilder sb = new StringBuilder(256);
                UIntPtr size;
                clGetPlatformInfo(platforms[i], 0x0902, (UIntPtr)256, sb, out size); // CL_PLATFORM_NAME
                info += "Platform " + i + ": " + sb.ToString();
                clGetPlatformInfo(platforms[i], 0x0901, (UIntPtr)256, sb, out size); // CL_PLATFORM_VERSION
                info += " (" + sb.ToString() + ")\n";
            }
            return info;
        } catch (Exception ex) {
            return "OpenCL exception: " + ex.Message;
        }
    }
}
"@
Add-Type -TypeDefinition $clCode -ErrorAction SilentlyContinue

Write-Output "=== Testing OpenCL ==="
try {
    Write-Output ([ClCheck]::TestOpenCL())
} catch {
    Write-Output "Error calling ClCheck: $_"
}

# 4. Check Vulkan registration
Write-Output "=== Vulkan Registry Values ==="
Get-ItemProperty "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers" -ErrorAction SilentlyContinue | Select-Object -Property * -ExcludeProperty PS*

# 5. Check OpenCL Registry Values
Write-Output "=== OpenCL Registry Values ==="
Get-ItemProperty "HKLM:\SOFTWARE\Khronos\OpenCL\Vendors" -ErrorAction SilentlyContinue | Select-Object -Property * -ExcludeProperty PS*
