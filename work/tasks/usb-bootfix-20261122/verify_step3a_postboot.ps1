$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

Write-Output ("SYS_TIME=" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Output ("UPTIME_SEC=" + [math]::Round([Environment]::TickCount64 / 1000.0, 1))

Write-Output "--- SERVICES ---"
Get-Service QCDX, sshd, elishbl, elishusb, elishbat, elishlink -EA SilentlyContinue |
    Select-Object Name, Status, StartType |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- QCOM0597 ---"
Get-PnpDevice -InstanceId 'ACPI\QCOM0597\0' -EA SilentlyContinue |
    Select-Object Status, Problem, InstanceId |
    Format-List | Out-String | Write-Output
try {
    $cf = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0' -Name ConfigFlags -EA Stop).ConfigFlags
    Write-Output ("QCOM0597_ConfigFlags=" + $cf)
} catch {
    Write-Output "QCOM0597_ConfigFlags=ERR"
}

Write-Output "--- DISPLAY PNP ---"
Get-PnpDevice -Class Display -EA SilentlyContinue |
    Select-Object Status, Problem, FriendlyName, InstanceId |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- DXGI ADAPTERS ---"
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DxgiVerify3a {
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    public struct ADAPTER_DESC {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst=128)] public string Description;
        public uint VendorId, DeviceId, SubSysId, Revision;
        public UIntPtr DedicatedVideoMemory, DedicatedSystemMemory, SharedSystemMemory;
        public long AdapterLuid;
    }
    [ComImport, Guid("770aae78-f26f-4dba-a829-253c83d1b387"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDXGIFactory1 {
        int SetPrivateData(); int SetPrivateDataInterface(); int GetPrivateData(); int GetParent();
        int EnumAdapters(uint i, out IntPtr a);
        int MakeWindowAssociation(); int GetWindowAssociation(); int CreateSwapChain(); int CreateSoftwareAdapter();
        int EnumAdapters1(uint i, out IDXGIAdapter1 a);
    }
    [ComImport, Guid("29038f61-3839-4626-91fd-086879011a05"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDXGIAdapter1 {
        int SetPrivateData(); int SetPrivateDataInterface(); int GetPrivateData(); int GetParent();
        int EnumOutputs();
        int GetDesc(out ADAPTER_DESC d);
    }
    [DllImport("dxgi.dll")] static extern int CreateDXGIFactory1(ref Guid riid, out IDXGIFactory1 f);
    public static void Run() {
        var g = new Guid("770aae78-f26f-4dba-a829-253c83d1b387");
        IDXGIFactory1 f;
        int hr = CreateDXGIFactory1(ref g, out f);
        if (hr != 0) { Console.WriteLine("DXGI_HR=0x" + hr.ToString("X")); return; }
        for (uint i = 0; i < 8; i++) {
            IDXGIAdapter1 a;
            int er = f.EnumAdapters1(i, out a);
            if (er != 0 || a == null) break;
            ADAPTER_DESC d;
            a.GetDesc(out d);
            Console.WriteLine(string.Format("Adapter[{0}]: '{1}' VID=0x{2:X} DID=0x{3:X} REV=0x{4:X} LUID=0x{5:X} DedMB={6} ShrMB={7}",
                i, d.Description, d.VendorId, d.DeviceId, d.Revision, d.AdapterLuid,
                (ulong)d.DedicatedVideoMemory/1048576, (ulong)d.SharedSystemMemory/1048576));
        }
    }
}
"@
[DxgiVerify3a]::Run()

Write-Output "--- REGISTRY DxKMD ---"
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -EA SilentlyContinue | Format-List | Out-String | Write-Output
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY' -EA SilentlyContinue | Format-List | Out-String | Write-Output

Write-Output "--- REGISTRY GraphicsDrivers ---"
$gd = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' -EA SilentlyContinue
Write-Output ("TdrDelay=" + $gd.TdrDelay + " TdrDdiDelay=" + $gd.TdrDdiDelay + " TdrLimitCount=" + $gd.TdrLimitCount + " TdrLevel=" + $gd.TdrLevel)

Write-Output "--- sshd DelayedAutostart ---"
$ss = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\sshd' -EA SilentlyContinue
Write-Output ("Start=" + $ss.Start + " DelayedAutostart=" + $ss.DelayedAutostart)

Write-Output "--- UI PROCESSES ---"
Get-Process dwm, explorer, sihost -EA SilentlyContinue |
    Select-Object Name, Id, Responding, @{N='CPU';E={[math]::Round($_.CPU, 2)}}, @{N='WS_MB';E={[math]::Round($_.WorkingSet64 / 1MB, 1)}} |
    Format-Table -AutoSize | Out-String | Write-Output

Write-Output "--- NVTBB TAIL 5 ---"
Get-Content 'C:\Windows\nvtbb.log' -Tail 5 -EA SilentlyContinue | Out-String | Write-Output

Write-Output "STEP3A_POSTBOOT_OK"
