$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

# 1. Get latest dgVoodoo2 release URL from GitHub API
Write-Host "Fetching latest dgVoodoo2 release..."
$relJson = curl.exe -s -k -L -H "User-Agent: elish-setup" "https://api.github.com/repos/dege-diosg/dgVoodoo2/releases/latest" | ConvertFrom-Json
$asset = $relJson.assets | Where-Object { $_.name -like "dgVoodoo2_*.zip" -and $_.name -notlike "*dbg*" } | Select-Object -First 1
Write-Host "Asset: $($asset.name) -> $($asset.browser_download_url)"

$dgZip = "C:\Games\dgVoodoo2.zip"
if (-not (Test-Path $dgZip) -or (Get-Item $dgZip).Length -lt 100000) {
    curl.exe -L -k -f -o $dgZip $asset.browser_download_url
}
Write-Host "dgVoodoo2 zip size: $((Get-Item $dgZip).Length) bytes"

$dgTmp = "C:\Games\dgVoodoo2"
Remove-Item $dgTmp -Recurse -Force -EA SilentlyContinue
& "C:\Program Files\7-Zip\7z.exe" x $dgZip "-o$dgTmp" -y | Out-Null

# 2. Rename ThirteenAG ASI Loader d3d8.dll -> dinput8.dll (so dgVoodoo2 can be d3d8.dll!)
if ((Test-Path "$vcDir\d3d8.dll") -and ((Get-Item "$vcDir\d3d8.dll").Length -gt 2000000)) {
    Move-Item "$vcDir\d3d8.dll" "$vcDir\dinput8.dll" -Force
    Write-Host "Moved ThirteenAG ASI loader d3d8.dll -> dinput8.dll"
}

# Disable UseD3D8to9 in scripts\global.ini (dgVoodoo2 handles D3D8->D3D11)
$gIni = "$vcDir\scripts\global.ini"
if (Test-Path $gIni) {
    (Get-Content $gIni -Raw) -replace 'UseD3D8to9=1', 'UseD3D8to9=0' | Set-Content $gIni -NoNewline
}

# Remove III.VC.SA.WindowedMode.asi so it doesn't conflict with dgVoodoo2
Remove-Item "$vcDir\scripts\III.VC.SA.WindowedMode.*" -Force -EA SilentlyContinue

# 3. Copy dgVoodoo2 x86 D3D8.dll (and D3DImm.dll / DDraw.dll if needed)
$dgD3D8 = Get-ChildItem $dgTmp -Recurse -Filter "D3D8.dll" | Where-Object { $_.FullName -like "*MS\x86*" } | Select-Object -First 1
Copy-Item $dgD3D8.FullName "$vcDir\d3d8.dll" -Force
Write-Host "Installed dgVoodoo2 D3D8.dll ($((Get-Item "$vcDir\d3d8.dll").Length) bytes)"

# 4. Write clean dgVoodoo.conf (D3D11 HW on Adreno 650, no watermark, borderless/fullscreen, classic+desktop modes)
$dgConf = @"
[General]
OutputAPI                           = d3d11_fl11_0
Adapters                            = all
FullScreenOutput                    = default
FullScreenMode                      = true
ScalingMode                         = stretched_ar
ProgressiveScanlineOrder            = false
EnumerateRefreshRates               = false
Brightness                          = 100
Color                               = 100
Contrast                            = 100
InheritedColorProfileInFullScreenMode = true
KeepWindowAspectRatio               = true
CaptureMouse                        = true
CenterAppWindow                     = true

[GeneralExt]
DesktopResolution                   =
DesktopBitDepth                     =
DeframerSize                        = 1
ImageScaleFactor                    = 1
CursorScaleFactor                   = 0
DisplayROI                          =
Resampling                          = bilinear
PresentationModel                   = auto
ColorSpace                          = appdriven
FreeMouse                           = false
WindowedAttributes                  = borderless
FullscreenAttributes                = fake
FPSLimit                            = 60
Environment                         =
SystemHookFlags                     =

[DirectX]
DisableAndPassThru                  = false
Videocard                           = dgVoodoo_virtual_3D_accelerated_card
VRAM                                = 512
Filtering                           = appdriven
DisableMipmapping                   = false
Resolution                          = unforced
Antialiasing                        = appdriven
AppControlledDepthBufferBitDepth    = true
dgVoodooWatermark                   = false
FastVideoMemoryAccess               = true

[DirectXExt]
AdapterIDType                       =
VendorID                            = 0x0
DeviceID                            = 0x0
SubsystemID                         = 0x0
RevisionID                          = 0x0
DefaultEnumeratedResolutions        = all
ExtraEnumeratedResolutions          = 1280x800, 1920x1200, 2560x1600
EnumeratedResolutionBitmaps         =
DitheringEffect                     = pure32bit
Dithering                           = forceon16bit
DitherOrderedMatrixSizeScale        = 0
DepthBuffersBitDepth                = appdriven
Default3DRenderFormat               = argb8888
MaxVSConstRegisters                 = 256
NPatchTesselationLevel              = 0
DisplayOutputEnableMask             = 0xffffffff
MSD3DDeviceNames                    = false
RTTexturesForceScaleAndMSAA         = true
SmoothedDepthSampling               = true
DeferredScreenModeSwitch            = false
PrimarySurfaceBatchedUpdate         = false
SuppressAMDShaderPrecompilation     = false
"@
[IO.File]::WriteAllText("$vcDir\dgVoodoo.conf", $dgConf, [Text.Encoding]::ASCII)
Write-Host "Wrote dgVoodoo.conf"

# 5. Launch GTA Vice City
Write-Host "=== Launching GTA Vice City with dgVoodoo2 (D3D8 -> D3D11) ==="
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 7

# 6. Inspect windows
$actSpy = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_vc.ps1'
Register-ScheduledTask -TaskName 'spy_vc' -Action $actSpy -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_vc'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'spy_vc' -Confirm:$false -EA SilentlyContinue | Out-Null

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    Write-Host "GTA ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
} else {
    Write-Host "GTA NOT RUNNING!"
}
Write-Host "=== Windows ==="
if (Test-Path C:\elish\vc_windows.txt) { Get-Content C:\elish\vc_windows.txt }

# 7. Capture screenshot (using simple script without nested here-string)
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
Start-Sleep -Seconds 4
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item "C:\elish\vc_live.png" -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
