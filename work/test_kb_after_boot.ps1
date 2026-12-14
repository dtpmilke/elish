# test_kb_after_boot.ps1 - runs on tablet after reboot
$res = @{}

# 1. Driver info
$driverPath = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$res['driver_hash'] = (Get-FileHash $driverPath -Algorithm SHA1).Hash
$res['volume_dirty'] = (fsutil dirty query C:)

# 2. Check System CPU
$cpu = (Get-Counter '\Process(System)\% Processor Time' -SampleInterval 1 -MaxSamples 2).CounterSamples[-1].CookedValue
$res['system_cpu_pct'] = [Math]::Round($cpu / [Environment]::ProcessorCount, 2)

# 3. Kill and restart TabTip with fresh TextInputHost
Stop-Process -Name TextInputHost, TabTip -Force -EA SilentlyContinue
Start-Sleep -Seconds 1

# Launch TabTip
Start-Process "C:\Program Files\Common Files\microsoft shared\ink\TabTip.exe" -EA SilentlyContinue
Start-Sleep -Seconds 3

# Switch language to Russian via Alt+Shift SendWait in user session
$switchScript = @'
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("%+{SHIFT}")
Start-Sleep -Milliseconds 800
[System.Windows.Forms.SendKeys]::SendWait("%+{SHIFT}")
Start-Sleep -Milliseconds 800

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtilPost {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiUtilPost]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 500

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_kb_p2f.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@
$switchScript | Set-Content -Encoding UTF8 'C:\elish\cap_p2f.ps1'

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_p2f.ps1'
Register-ScheduledTask -TaskName 'elish-cap-p2f' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-p2f'
for ($i=0; $i -lt 30; $i++) { if (Test-Path 'C:\elish\screen_kb_p2f.png') { break }; Start-Sleep -Milliseconds 500 }
Unregister-ScheduledTask -TaskName 'elish-cap-p2f' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_p2f.ps1' -Force -ErrorAction SilentlyContinue

$res['screenshot_captured'] = Test-Path 'C:\elish\screen_kb_p2f.png'
if ($res['screenshot_captured']) {
    $res['screenshot_bytes'] = (Get-Item 'C:\elish\screen_kb_p2f.png').Length
}

$res | ConvertTo-Json | Set-Content 'C:\elish\test_kb_p2f_result.json'
$res | ConvertTo-Json
