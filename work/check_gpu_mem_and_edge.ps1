# check_gpu_mem_and_edge.ps1
Write-Host "=== EDGE BINARY ARCHITECTURE ==="
$edgeExe = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (Test-Path $edgeExe) {
    # Check architecture from PE header
    $bytes = [System.IO.File]::ReadAllBytes($edgeExe)
    $peOffset = [BitConverter]::ToInt32($bytes, 0x3C)
    $machine = [BitConverter]::ToUInt16($bytes, $peOffset + 4)
    Write-Host "msedge.exe Machine type: 0x$($machine.ToString('X4')) (0xAA64=ARM64, 0x8664=AMD64, 0x014C=i386, 0xA641=ARM64EC)"
}

Write-Host "`n=== GPU VIDEO MEMORY IN REGISTRY & DXDIAG ==="
$c0003 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
$p = Get-ItemProperty $c0003
Write-Host "HardwareInformation.MemorySize: $($p.'HardwareInformation.MemorySize')"

# Check DirectX MaxDedicatedVideoMemory
$dx = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\DirectX' -ErrorAction SilentlyContinue
Write-Host "DirectX MaxDedicatedVideoMemory: $($dx.MaxDedicatedVideoMemory)"

Write-Host "`n=== D3D VIDEO / DXVA CAPABILITIES ==="
# Check dxdiag / display information via WMI
Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion, VideoProcessor, VideoArchitecture | Format-List | Out-String | Write-Host

Write-Host "`n=== GPU ENGINE LOAD (Task Manager Perf Counters) ==="
Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue | 
    Select-Object -ExpandProperty CounterSamples | 
    Where-Object { $_.CookedValue -gt 0 } | 
    Select-Object InstanceName, CookedValue | Format-Table -AutoSize | Out-String | Write-Host
