$ErrorActionPreference = 'Continue'
'=== 1. SYSTEM & UPTIME ==='
$os = Get-CimInstance Win32_OperatingSystem
"OS: $($os.Caption) Build $($os.BuildNumber) | Boot: $($os.LastBootUpTime) | Uptime: $([math]::Round(((Get-Date) - $os.LastBootUpTime).TotalMinutes, 1)) min"

'=== 2. GPU & DISPLAY ADAPTER ==='
Get-CimInstance Win32_VideoController | Select-Object Name, Status, DriverVersion, AdapterRAM, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate, VideoProcessor | Format-List

'=== 3. DRIVER BINARY & SIGNATURE ==='
$drv = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
"qcdxkm8250.sys SHA1: $((Get-FileHash -Algorithm SHA1 $drv).Hash)"
"qcdxkm8250.sys SIG:  $((Get-AuthenticodeSignature $drv).Status)"

'=== 4. DX11 HARDWARE ACCELERATION CHECK ==='
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class D3D11Check {
    [DllImport("d3d11.dll")]
    public static extern int D3D11CreateDevice(
        IntPtr pAdapter, int DriverType, IntPtr Software, uint Flags,
        uint[] pFeatureLevels, uint FeatureLevels, uint SDKVersion,
        out IntPtr ppDevice, out uint pFeatureLevel, out IntPtr ppImmediateContext);
    [DllImport("dxgi.dll")]
    public static extern int CreateDXGIFactory1(ref Guid riid, out IntPtr ppFactory);
}
"@
$fls = [uint32[]]@(0xc100, 0xc000, 0xb100, 0xb000, 0xa100, 0xa000)
$dev = [IntPtr]::Zero; $ctx = [IntPtr]::Zero; [uint32]$fl = 0
$hr = [D3D11Check]::D3D11CreateDevice([IntPtr]::Zero, 1, [IntPtr]::Zero, 0, $fls, $fls.Length, 7, [ref]$dev, [ref]$fl, [ref]$ctx)
"D3D11CreateDevice(HARDWARE): HRESULT=0x$($hr.ToString('X8')) FeatureLevel=0x$($fl.ToString('X4')) DevicePtr=0x$($dev.ToString('X'))"

'=== 5. ALL PROBLEM / ERROR PNP DEVICES (Present only) ==='
$bad = Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' }
if ($bad) {
    $bad | Select-Object Class, FriendlyName, Status, Problem, InstanceId | Format-Table -AutoSize
} else {
    'NONE (all present devices OK)'
}

'=== 6. KEY HARDWARE DEVICES STATUS ==='
Get-PnpDevice -PresentOnly | Where-Object {
    $_.Class -in @('Display','Net','MEDIA','AudioEndpoint','HIDClass','Bluetooth','Battery','System') -and
    ($_.FriendlyName -match 'Adreno|Qualcomm|Wi-Fi|QCA|Touch|Novatek|Audio|Sound|Bluetooth|Battery|elish|KTZ|Brightness|USB|PCI|SMMU')
} | Select-Object Class, Status, FriendlyName | Sort-Object Class, FriendlyName | Format-Table -AutoSize

'=== 7. KEY SERVICES & TASKS ==='
Get-Service QCDX, qcwlan, elishbl, elishpcie, Audiosrv, sshd -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType | Format-Table -AutoSize
Get-ScheduledTask | Where-Object { $_.TaskPath -match 'elish' -or $_.TaskName -match 'elish' } | Select-Object TaskPath, TaskName, State | Format-Table -AutoSize

'=== 8. GPU / TDR / DISPLAY / NTFS ERRORS SINCE BOOT ==='
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$os.LastBootUpTime} -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Display|Dxgkrnl|Graphics|qcdx|qcwlan|Ntfs' -and $_.Level -le 3 }
if ($ev) {
    $ev | Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, Message | Format-List
} else {
    'ZERO errors/warnings from Display/Dxgkrnl/qcdx/qcwlan/Ntfs since boot!'
}
