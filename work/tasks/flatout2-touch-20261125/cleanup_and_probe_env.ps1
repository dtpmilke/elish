$ErrorActionPreference = 'Continue'
Get-Process FlatOut2, gta-vc -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

# Remove FlatOut 2, GTAVC, VC setup archives, their desktop shortcuts, and temp fo2_* diagnostic folders
$targets = @(
    'C:\Games\FlatOut 2',
    'C:\Games\GTAVC',
    'C:\Games\gtavc.7z',
    'C:\Games\GTAVC.WidescreenFix.zip',
    'C:\Games\III.VC.SA.WindowedMode.zip',
    'C:\Games\SilentPatchVC.zip',
    'C:\Games\d3d8.dll',
    'C:\Users\user\Desktop\FlatOut 2.lnk',
    'C:\Users\user\Desktop\GTA Vice City.lnk'
)
foreach ($t in $targets) {
    if (Test-Path $t) {
        Remove-Item -LiteralPath $t -Recurse -Force -ErrorAction SilentlyContinue
        Write-Output "REMOVED: $t"
    }
}
Get-ChildItem C:\elish -Directory -Filter 'fo2_*' -ErrorAction SilentlyContinue | ForEach-Object {
    Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
    Write-Output "REMOVED: $($_.FullName)"
}

Write-Output "=== Free Space After Cleanup ==="
Get-PSDrive -PSProvider FileSystem | Select-Object Name,@{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}} | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Appx Store/Xbox ==="
Get-AppxPackage | Where-Object { $_.Name -match 'Store|Xbox|Gaming' } | Select-Object Name,Version | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Winget msstore test ==="
winget search "Asphalt" --source msstore --accept-source-agreements 2>&1 | Select-Object -First 20 | Out-String | Write-Output

Write-Output "=== OpenGL / DX12 capability check ==="
Get-Item 'C:\Windows\System32\opengl32.dll','C:\Windows\SysWOW64\opengl32.dll','C:\Windows\System32\d3d11.dll','C:\Windows\System32\d3d12.dll' -ErrorAction SilentlyContinue | Select-Object Name,DirectoryName,Length | Format-Table -AutoSize | Out-String | Write-Output
Get-AppxPackage *OpenCL* -ErrorAction SilentlyContinue | Select-Object Name,Version | Format-Table -AutoSize | Out-String | Write-Output
Get-AppxPackage *GL* -ErrorAction SilentlyContinue | Select-Object Name,Version | Format-Table -AutoSize | Out-String | Write-Output
