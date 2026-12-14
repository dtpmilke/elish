# check_dxva.ps1
# Query supported DXVA / D3D11 video decoder profiles
$code = @"
using System;
using System.Runtime.InteropServices;

public class DxvaProbe {
    // D3D11 CreateDevice and VideoDevice query
    [DllImport("d3d11.dll")]
    public static extern int D3D11CreateDevice(
        IntPtr pAdapter,
        int DriverType,
        IntPtr Software,
        uint Flags,
        IntPtr[] pFeatureLevels,
        uint FeatureLevels,
        uint SDKVersion,
        out IntPtr ppDevice,
        out int pFeatureLevel,
        out IntPtr ppImmediateContext
    );
}
"@
Add-Type -TypeDefinition $code -ErrorAction SilentlyContinue

Write-Host "Probing D3D11 / DXVA capabilities..."
# We can check Media Foundation video decoder transforms in Registry!
Write-Host "=== MFT VIDEO DECODERS IN REGISTRY ==="
Get-ChildItem "HKLM:\SOFTWARE\Classes\MediaFoundation\Transforms\Categories\d6c02d4b-6833-45b4-971a-05a4b04bab91" -ErrorAction SilentlyContinue | ForEach-Object {
    $guid = $_.PSChildName
    $name = (Get-ItemProperty "HKLM:\SOFTWARE\Classes\MediaFoundation\Transforms\$guid" -ErrorAction SilentlyContinue).'(default)'
    Write-Host "Decoder: $name ($guid)"
}

Write-Host "`n=== MFT VIDEO ENCODERS IN REGISTRY ==="
Get-ChildItem "HKLM:\SOFTWARE\Classes\MediaFoundation\Transforms\Categories\f79eac7d-e545-4387-bdee-d647d7bde42a" -ErrorAction SilentlyContinue | ForEach-Object {
    $guid = $_.PSChildName
    $name = (Get-ItemProperty "HKLM:\SOFTWARE\Classes\MediaFoundation\Transforms\$guid" -ErrorAction SilentlyContinue).'(default)'
    Write-Host "Encoder: $name ($guid)"
}
