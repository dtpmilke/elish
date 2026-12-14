$report = [ordered]@{}

# 1. Video Controller
$vc = Get-CimInstance Win32_VideoController
$report["VideoController"] = [ordered]@{
    Name = $vc.Name
    DriverVersion = $vc.DriverVersion
    DriverDate = $vc.DriverDate
    AdapterRAM_MB = [math]::Round($vc.AdapterRAM / 1MB, 2)
    VideoProcessor = $vc.VideoProcessor
    InstalledDisplayDrivers = $vc.InstalledDisplayDrivers
}

# 2. Registry Display Driver Class
$classKeys = Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}" -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match '^\d{4}$' }
$classInfo = @()
foreach ($k in $classKeys) {
    $p = Get-ItemProperty $k.PSPath
    if ($p.DriverDesc -or $p.UserModeDriverName) {
        $classInfo += [ordered]@{
            Key = $k.PSChildName
            DriverDesc = $p.DriverDesc
            ProviderName = $p.ProviderName
            UserModeDriverName = $p.UserModeDriverName
            UserModeDriverNameWoW = $p.UserModeDriverNameWoW
            UserModeDriverNameARM = $p.UserModeDriverNameARM
            OpenGLDriverName = $p.OpenGLDriverName
            OpenGLVersion = $p.OpenGLVersion
            OpenGLFlags = $p.OpenGLFlags
        }
    }
}
$report["ClassDrivers"] = $classInfo

# 3. Vulkan Check
$vulkanDll = Test-Path "C:\Windows\System32\vulkan-1.dll"
$vulkanReg = Get-ChildItem "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers" -ErrorAction SilentlyContinue | ForEach-Object { Get-ItemProperty $_.PSPath }
$vulkanRegRoot = Get-ItemProperty "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers" -ErrorAction SilentlyContinue
$vulkanFiles = Get-ChildItem "C:\Windows\System32\*vulkan*" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name
$report["Vulkan"] = [ordered]@{
    VulkanDllPresent = $vulkanDll
    DriversKeyValues = if ($vulkanRegRoot) { ($vulkanRegRoot.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Select-Object Name, Value) } else { "None" }
    VulkanFilesSystem32 = $vulkanFiles
}

# 4. OpenCL Check
$openclDll = Test-Path "C:\Windows\System32\OpenCL.dll"
$openclReg = Get-ItemProperty "HKLM:\SOFTWARE\Khronos\OpenCL\Vendors" -ErrorAction SilentlyContinue
$report["OpenCL"] = [ordered]@{
    OpenCLDllPresent = $openclDll
    Vendors = if ($openclReg) { ($openclReg.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Select-Object Name, Value) } else { "None" }
}

# 5. DriverStore Graphics Driver Package contents
$dsDirs = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx*" -Directory -ErrorAction SilentlyContinue
$dsFiles = @()
foreach ($d in $dsDirs) {
    $files = Get-ChildItem $d.FullName -File | Select-Object Name, Length
    $dsFiles += [ordered]@{
        Folder = $d.Name
        Files = $files
    }
}
$report["DriverStore_qcdx"] = $dsFiles

# 6. Media Foundation Video Decoders (MFTs)
$mftDecoders = @()
$mftPath = "HKLM:\SOFTWARE\Classes\MediaFoundation\Transforms\Categories\{f79e6c5d-e621-4d96-8a0e-40d73f67ac16}"
if (Test-Path $mftPath) {
    $mftKeys = Get-ChildItem $mftPath -ErrorAction SilentlyContinue
    foreach ($mk in $mftKeys) {
        $name = (Get-ItemProperty $mk.PSPath).'(default)'
        $clsidPath = "HKLM:\SOFTWARE\Classes\CLSID\$($mk.PSChildName)\InprocServer32"
        $dll = (Get-ItemProperty $clsidPath -ErrorAction SilentlyContinue).'(default)'
        $mftDecoders += [ordered]@{
            Name = $name
            CLSID = $mk.PSChildName
            Dll = $dll
        }
    }
}
$report["MediaFoundation_Decoders"] = $mftDecoders

# 7. Appx Video Extensions (AV1, VP9, HEVC)
$videoApps = Get-AppxPackage -AllUsers *video* -ErrorAction SilentlyContinue | Select-Object Name, Version, PackageFullName
$vp9App = Get-AppxPackage -AllUsers *vp9* -ErrorAction SilentlyContinue | Select-Object Name, Version, PackageFullName
$av1App = Get-AppxPackage -AllUsers *av1* -ErrorAction SilentlyContinue | Select-Object Name, Version, PackageFullName
$hevcApp = Get-AppxPackage -AllUsers *hevc* -ErrorAction SilentlyContinue | Select-Object Name, Version, PackageFullName
$report["AppxVideoCodecs"] = [ordered]@{
    VideoExtensions = $videoApps
    VP9 = $vp9App
    AV1 = $av1App
    HEVC = $hevcApp
}

# 8. Direct3D / DirectX Test via C# PInvoke
$csharp = @"
using System;
using System.Runtime.InteropServices;

public class DxCheck {
    [DllImport("d3d11.dll")]
    public static extern int D3D11CreateDevice(
        IntPtr pAdapter,
        int DriverType,
        IntPtr Software,
        uint Flags,
        int[] pFeatureLevels,
        uint FeatureLevels,
        uint SDKVersion,
        out IntPtr ppDevice,
        out int pFeatureLevel,
        out IntPtr ppImmediateContext);

    [DllImport("d3d12.dll")]
    public static extern int D3D12CreateDevice(
        IntPtr pAdapter,
        int MinimumFeatureLevel,
        ref Guid riid,
        out IntPtr ppDevice);

    public static string CheckD3D11() {
        try {
            IntPtr device, context;
            int featureLevel;
            int[] levels = new int[] { 0xc100, 0xc000, 0xb100, 0xb000, 0xa100, 0xa000, 0x9300 }; // 12_1, 12_0, 11_1, 11_0, 10_1, 10_0, 9_3
            int hr = D3D11CreateDevice(IntPtr.Zero, 1, IntPtr.Zero, 0, levels, (uint)levels.Length, 7, out device, out featureLevel, out context);
            if (hr == 0) {
                string flStr = string.Format("0x{0:X4}", featureLevel);
                if (featureLevel == 0xb000) flStr = "11_0";
                else if (featureLevel == 0xb100) flStr = "11_1";
                else if (featureLevel == 0xc000) flStr = "12_0";
                else if (featureLevel == 0xc100) flStr = "12_1";
                if (device != IntPtr.Zero) Marshal.Release(device);
                if (context != IntPtr.Zero) Marshal.Release(context);
                return "OK: FeatureLevel=" + flStr;
            } else {
                return "FAIL: hr=0x" + hr.ToString("X8");
            }
        } catch (Exception ex) {
            return "ERR: " + ex.Message;
        }
    }

    public static string CheckD3D12() {
        try {
            Guid iid = new Guid("189819f1-1db6-4b57-be54-1821339b85f7"); // ID3D12Device
            IntPtr device;
            int hr = D3D12CreateDevice(IntPtr.Zero, 0xb000, ref iid, out device); // D3D_FEATURE_LEVEL_11_0
            if (hr == 0) {
                if (device != IntPtr.Zero) Marshal.Release(device);
                return "OK: D3D12 device created successfully";
            } else {
                return "FAIL: hr=0x" + hr.ToString("X8");
            }
        } catch (Exception ex) {
            return "ERR: " + ex.Message;
        }
    }
}
"@

Add-Type -TypeDefinition $csharp -ErrorAction SilentlyContinue
$d3d11Result = [DxCheck]::CheckD3D11()
$d3d12Result = [DxCheck]::CheckD3D12()
$report["D3D11_Device"] = $d3d11Result
$report["D3D12_Device"] = $d3d12Result

$report | ConvertTo-Json -Depth 6 | Out-File -FilePath "C:\elish\graphics_stack_report.json" -Encoding utf8
Write-Output "Report saved to C:\elish\graphics_stack_report.json"
Get-Content "C:\elish\graphics_stack_report.json"
