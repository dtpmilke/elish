Write-Host "=== TBVGPE Roaming ==="
Get-ChildItem 'C:\Users\user\AppData\Roaming\TBVGPE' -Recurse -ErrorAction SilentlyContinue | Select-Object FullName, Length | Select-Object -First 20

taskkill /F /IM FlatOut2.exe 2>$null | Out-Null
Remove-Item 'C:\Games\FlatOut 2\dxwrapper.dll','C:\Games\FlatOut 2\dxwrapper.ini','C:\Games\FlatOut 2\d3d9.dll','C:\Games\FlatOut 2\dxwrapper*.log' -Force -ErrorAction SilentlyContinue

Copy-Item 'C:\Games\dgVoodoo2\MS\x86\D3D9.dll' 'C:\Games\FlatOut 2\D3D9.dll' -Force

$dgConf = @"
[General]
OutputAPI = d3d11_fl11_0
Adapters = all
FullScreenOutput = default
FullScreenMode = false
ScalingMode = stretched
KeepWindowAspectRatio = false
CaptureMouse = false
CenterAppWindow = true
DisableScreenSaver = true

[GeneralExt]
DesktopResolution = 1280x800
FullscreenAttributes = Fake

[DirectX]
DisableAndPassThru = false
Videocard = dgVoodoo_Virtual_3D_Accelerated_Card
VRAM = 512
Filtering = appdriven
DisableMipmapping = false
Resolution = h:1280, v:800
Antialiasing = off
AppControlledDepthBuffer = true
dgVoodooWatermark = false
FastVideoMemoryAccess = true
"@
Set-Content -Path 'C:\Games\FlatOut 2\dgVoodoo.conf' -Value $dgConf -Encoding ASCII

$runFo2 = @"
`$p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Milliseconds 500
try {
    `$p.ProcessorAffinity = [IntPtr]240
    `$p.PriorityClass = 'High'
} catch {}
`$p.WaitForExit()
"@
Set-Content -Path 'C:\elish\run_fo2_800p.ps1' -Value $runFo2 -Encoding UTF8
Write-Host "dgVoodoo2 deployed to FlatOut 2"
