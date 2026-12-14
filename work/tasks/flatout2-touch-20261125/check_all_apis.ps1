$ErrorActionPreference = 'Continue'
Write-Output "=== Running test_graphics_capabilities.ps1 ==="
if (Test-Path 'C:\elish\test_graphics_capabilities.ps1') {
    & 'C:\elish\test_graphics_capabilities.ps1' | Out-String | Write-Output
}
Write-Output "=== OpenCL / OpenGL Compatibility Pack DLLs ==="
$mp = Get-AppxPackage Microsoft.D3DMappingLayers -ErrorAction SilentlyContinue
if ($mp) {
    $mp.InstallLocation | Write-Output
    Get-ChildItem $mp.InstallLocation -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 30 FullName, Length | Format-Table -AutoSize | Out-String | Write-Output
}
