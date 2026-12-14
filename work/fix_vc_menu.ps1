$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

# 1. Kill gta-vc and check Display/TDR events in System log
Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

Write-Host "=== Recent Display/GPU/TDR Events (last 15m) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-15)} -MaxEvents 40 -EA SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Display|qcdx|DXG|dxgkrnl|Video' -or $_.Id -in 4101, 4109 } |
    ForEach-Object { Write-Host "$($_.TimeCreated) [$($_.ProviderName) #$($_.Id)] $($_.Message.Substring(0,[Math]::Min(250,$_.Message.Length)))" }

# 2. Rename movies -> movies_bak to skip intro videos that hang on black screen
if (Test-Path "$vcDir\movies") {
    Rename-Item "$vcDir\movies" "movies_bak" -Force
    Write-Host "Renamed movies -> movies_bak (skips intro videos)"
}

# 3. Tune dgVoodoo.conf: clean borderless windowed D3D11, no FastVideoMemoryAccess, 1280x800
$dgConf = @"
[General]
OutputAPI                           = d3d11_fl11_0
Adapters                            = all
FullScreenOutput                    = default
FullScreenMode                      = false
ScalingMode                         = stretched_ar
ProgressiveScanlineOrder            = false
EnumerateRefreshRates               = false
Brightness                          = 100
Color                               = 100
Contrast                            = 100
KeepWindowAspectRatio               = true
CaptureMouse                        = true
CenterAppWindow                     = true

[GeneralExt]
DeframerSize                        = 1
ImageScaleFactor                    = 1
CursorScaleFactor                   = 0
Resampling                          = bilinear
PresentationModel                   = auto
ColorSpace                          = appdriven
FreeMouse                           = false
WindowedAttributes                  = borderless, fullscreensize
FullscreenAttributes                = fake
FPSLimit                            = 60

[DirectX]
DisableAndPassThru                  = false
Videocard                           = dgVoodoo_virtual_3D_accelerated_card
VRAM                                = 512
Filtering                           = appdriven
DisableMipmapping                   = false
Resolution                          = 1280x800
Antialiasing                        = appdriven
AppControlledDepthBufferBitDepth    = true
dgVoodooWatermark                   = false
FastVideoMemoryAccess               = false

[DirectXExt]
DefaultEnumeratedResolutions        = all
ExtraEnumeratedResolutions          = 1280x800, 1920x1200, 2560x1600
DitheringEffect                     = pure32bit
Dithering                           = appdriven
DepthBuffersBitDepth                = appdriven
Default3DRenderFormat               = argb8888
MaxVSConstRegisters                 = 256
DisplayOutputEnableMask             = 0xffffffff
MSD3DDeviceNames                    = false
RTTexturesForceScaleAndMSAA         = false
SmoothedDepthSampling               = true
"@
[IO.File]::WriteAllText("$vcDir\dgVoodoo.conf", $dgConf, [Text.Encoding]::ASCII)
Write-Host "Updated dgVoodoo.conf (borderless, 1280x800, FastVideoMemoryAccess=false)"

# 4. Launch gta-vc.exe directly (WorkingDirectory = $vcDir, no blocking cmd window!)
$act = New-ScheduledTaskAction -Execute "$vcDir\gta-vc.exe" -WorkingDirectory $vcDir
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 7

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    Write-Host "GTA ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
} else {
    Write-Host "GTA NOT RUNNING!"
}

# 5. Capture screenshot
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
for ($i = 0; $i -lt 12; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'cap_live').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item C:\elish\vc_live.png -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
