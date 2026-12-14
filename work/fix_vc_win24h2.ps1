$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 300

# Fix Win11 24H2 (26100) transparent window bug in dgVoodoo2:
# Remove 'fake' from FullscreenAttributes and 'borderless' from WindowedAttributes; use clean Windowed 1280x800 first (Alt+Enter switches to fullscreen)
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
WindowedAttributes                  =
FullscreenAttributes                =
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
Write-Host "Updated dgVoodoo.conf: clean windowed 1280x800 (no fake/borderless Win11 24H2 transparency bug)"
