$ErrorActionPreference = 'Continue'
Write-Host "=== VERIFYING P2I ON TABLET ==="

# 1. Driver hashes
Write-Host "--- Driver hashes ---"
$driverPath = "C:\Windows\System32\drivers\qcdxkm8250.sys"
if (Test-Path $driverPath) {
    $h = Get-FileHash -Algorithm SHA1 $driverPath
    Write-Host "drivers\qcdxkm8250.sys: $($h.Hash)"
}

# 2. Service status
Write-Host "--- Service status ---"
Get-Service -Name qcdx, elishbl -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType | Format-Table -AutoSize

# 3. Brightness interfaces in DeviceClasses
Write-Host "--- Brightness DeviceClasses ---"
$b2Guid = "{148a3c98-0ecd-465a-b634-b05f195f7739}"
$bGuid = "{faddda96-ccc2-4112-9f17-91b6e4e5e43f}"

$b2Key = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\$b2Guid"
$bKey = "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses\$bGuid"

Write-Host "Checking GUID_DEVINTERFACE_BRIGHTNESS_2 ($b2Guid):"
if (Test-Path $b2Key) {
    Get-ChildItem $b2Key | ForEach-Object {
        $dev = $_.PSChildName
        $devKey = Join-Path $b2Key $dev
        $entry = Get-ItemProperty $devKey -ErrorAction SilentlyContinue
        $devProps = Get-ItemProperty (Join-Path $devKey "#") -ErrorAction SilentlyContinue
        Write-Host "  Found device: $dev"
        Write-Host "    DeviceEnabled: $($entry.DeviceEnabled)"
        Write-Host "    DeviceInstance: $($devProps.DeviceInstance)"
    }
} else {
    Write-Host "  NOT FOUND in DeviceClasses!"
}

Write-Host "Checking GUID_DEVINTERFACE_BRIGHTNESS ($bGuid):"
if (Test-Path $bKey) {
    Get-ChildItem $bKey | ForEach-Object {
        $dev = $_.PSChildName
        Write-Host "  Found device: $dev"
    }
} else {
    Write-Host "  NOT FOUND in DeviceClasses!"
}

# 4. WMI MonitorBrightness
Write-Host "--- WMI MonitorBrightness ---"
Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightness -ErrorAction SilentlyContinue | Select-Object InstanceName, Active, CurrentBrightness, Levels | Format-List
Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue | Select-Object InstanceName, Active | Format-List

# 5. Take screenshot
Write-Host "--- Taking screenshot ---"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bitmap = New-Object System.Drawing.Bitmap($screen.Width, $screen.Height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
$bitmap.Save("C:\Users\user\screen_p2i.png", [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose()
$bitmap.Dispose()
Write-Host "Screenshot saved to C:\Users\user\screen_p2i.png"
