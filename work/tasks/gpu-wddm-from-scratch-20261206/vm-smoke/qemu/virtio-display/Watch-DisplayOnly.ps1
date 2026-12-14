param([Parameter(Mandatory)][string]$SerialLog)
$ErrorActionPreference = 'Stop'
$lab = Split-Path -Parent $PSScriptRoot
$serial = Join-Path $lab (Split-Path -Leaf $SerialLog)
$deadline = [DateTime]::UtcNow.AddMinutes(7)
do {
    if ((Test-Path -LiteralPath $serial) -and
        (Select-String -LiteralPath $serial -SimpleMatch 'VIRTIO_DISPLAY_PATTERN_BEGIN' -Quiet)) { break }
    if ((Test-Path -LiteralPath $serial) -and
        (Select-String -LiteralPath $serial -Pattern 'fullyqualifiederrorid|did not start|PnPUtil install exit' -Quiet)) {
        Get-Content -LiteralPath $serial -Tail 32
        throw 'Display-only setup failed in the guest.'
    }
    if ([DateTime]::UtcNow -ge $deadline) { throw 'Timed out waiting for the guest display test.' }
    Start-Sleep -Seconds 2
} while ($true)

$samples = @'
from pathlib import Path
import sys
from PIL import Image

root = Path(sys.argv[1])
with Image.open(root / "scanout.ppm") as frame:
    rgb = frame.convert("RGB")
    points = ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75))
    expected = ((255, 0, 255), (0, 255, 255), (0, 0, 255), (255, 255, 0))
    actual = tuple(rgb.getpixel((int(x * rgb.width), int(y * rgb.height))) for x, y in points)
    if actual != expected:
        sys.exit(1)
    rgb.save(root / "scanout.png")
    print(f"VIRTIO_SCANOUT_PATTERN_MATCH size={rgb.width}x{rgb.height} colors={actual}")
'@
$end = [DateTime]::UtcNow.AddSeconds(35)
do {
    & (Join-Path $lab 'Invoke-LabQmp.ps1') screendump -VirtioDisplay | Out-Null
    $samples | python - $PSScriptRoot
    if ($LASTEXITCODE -eq 0) { return }
    Start-Sleep -Milliseconds 750
} while ([DateTime]::UtcNow -lt $end)
throw 'VirtIO scanout did not match the test image.'
