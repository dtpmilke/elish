$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

# 1. Restore UseD3D8to9=1
$gIni = "$vcDir\scripts\global.ini"
(Get-Content $gIni -Raw) -replace 'UseD3D8to9=0', 'UseD3D8to9=1' | Set-Content $gIni -NoNewline

# 2. Download III.VC.SA.WindowedMode from ThirteenAG
$wmZip = "C:\Games\III.VC.SA.WindowedMode.zip"
$wmUrl = "https://github.com/ThirteenAG/III.VC.SA.WindowedMode/releases/latest/download/III.VC.SA.WindowedMode.zip"
Write-Host "Downloading III.VC.SA.WindowedMode.zip..."
curl.exe -L -k -f -o $wmZip $wmUrl
if (-not (Test-Path $wmZip) -or (Get-Item $wmZip).Length -lt 5000) {
    # Fallback tag
    $wmUrl2 = "https://github.com/ThirteenAG/III.VC.SA.WindowedMode/releases/download/v1.13/III.VC.SA.WindowedMode.zip"
    Write-Host "Trying fallback URL..."
    curl.exe -L -k -f -o $wmZip $wmUrl2
}
Write-Host "Downloaded size: $((Get-Item $wmZip -EA SilentlyContinue).Length) bytes"

# Extract to temp and inspect structure
$tmpDir = "C:\Games\wm_tmp"
Remove-Item $tmpDir -Recurse -Force -EA SilentlyContinue
& "C:\Program Files\7-Zip\7z.exe" x $wmZip "-o$tmpDir" -y | Out-Null
Get-ChildItem $tmpDir -Recurse -File | ForEach-Object {
    Write-Host "Found: $($_.FullName)"
    if ($_.Extension -in '.asi', '.ini') {
        Copy-Item $_.FullName "$vcDir\scripts\$($_.Name)" -Force
    }
}

Write-Host "=== WindowedMode INI ==="
$wmIni = Get-ChildItem "$vcDir\scripts" -Filter "*WindowedMode*.ini" | Select-Object -First 1
if ($wmIni) { Get-Content $wmIni.FullName }

# 3. Launch GTA Vice City
Write-Host "=== Launching GTA Vice City ==="
$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 7

# 4. Inspect windows
$actSpy = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_vc.ps1'
Register-ScheduledTask -TaskName 'spy_vc' -Action $actSpy -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_vc'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'spy_vc' -Confirm:$false -EA SilentlyContinue | Out-Null

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
if ($p) {
    Write-Host "GTA ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
} else {
    Write-Host "GTA NOT RUNNING!"
}
Write-Host "=== Windows ==="
if (Test-Path C:\elish\vc_windows.txt) { Get-Content C:\elish\vc_windows.txt }

# 5. Also capture screenshot with AllowStartIfOnBatteries
$capScript = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtil2 {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[DpiUtil2]::SetProcessDPIAware() | Out-Null
$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bmp.Save("C:\elish\vc_live.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
[IO.File]::WriteAllText("C:\elish\cap_live.ps1", $capScript, [Text.Encoding]::ASCII)
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
Start-Sleep -Seconds 4
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item "C:\elish\vc_live.png" -EA SilentlyContinue
Write-Host "Screenshot C:\elish\vc_live.png: $($fi.Length) bytes at $($fi.LastWriteTime)"
