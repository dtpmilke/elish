Write-Output "=== SysWOW64 / System32 Vulkan & D3D ==="
Get-ChildItem C:\Windows\SysWOW64\vulkan*,C:\Windows\System32\vulkan*,C:\Windows\System32\DriverStore\FileRepository\*qc*\qcvk*,C:\Windows\System32\DriverStore\FileRepository\*qc*\*vulkan*,C:\Windows\System32\DriverStore\FileRepository\*qc*\*dx11* -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize

Write-Output "=== C:\Games\dgVoodoo2 ==="
Get-ChildItem C:\Games\dgVoodoo2 -Recurse -File -ErrorAction SilentlyContinue | Select-Object FullName,Length | Format-Table -AutoSize

Write-Output "=== check_codecs_and_vulkan.ps1 ==="
Get-Content C:\elish\check_codecs_and_vulkan.ps1 -ErrorAction SilentlyContinue | Select-Object -First 60
