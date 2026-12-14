$inf = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*\qcdx8250.inf" -ErrorAction SilentlyContinue | Select-Object -First 1

if ($inf) {
    Write-Output "Found INF: $($inf.FullName)"
    $content = Get-Content $inf.FullName
    Write-Output "=== Vulkan lines in INF ==="
    $content | Select-String -Pattern "vulkan|qcvk|Khronos" -Context 1,1 | Select-Object -First 20 | Out-String | Write-Output

    Write-Output "=== OpenCL lines in INF ==="
    $content | Select-String -Pattern "OpenCL" -Context 1,1 | Select-Object -First 20 | Out-String | Write-Output

    Write-Output "=== Video/MF/Codec lines in INF ==="
    $content | Select-String -Pattern "viddec|MFTransform|MediaFoundation|Decoder" -Context 1,1 | Select-Object -First 20 | Out-String | Write-Output

    Write-Output "=== All files in INF package ==="
    Get-ChildItem $inf.DirectoryName | Select-Object Name, Length | Format-Table -AutoSize | Out-String | Write-Output
} else {
    Write-Output "INF not found"
}
