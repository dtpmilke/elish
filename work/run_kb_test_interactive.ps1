$res = @{}

# 1. Driver and volume checks
$driverPath = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$res['driver_sha1'] = (Get-FileHash $driverPath -Algorithm SHA1).Hash
$res['volume_dirty'] = (fsutil dirty query C:)

# 2. Check GPU device status
$gpu = Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | Select-Object -Property FriendlyName, Status, Problem, InstanceId
$res['gpu_status'] = $gpu.Status
$res['gpu_name'] = $gpu.FriendlyName

# 3. CPU measurement of System PID 4 (time diff method)
$p1 = Get-Process -Id 4
$t1 = $p1.TotalProcessorTime
$sw = [System.Diagnostics.Stopwatch]::StartNew()
Start-Sleep -Seconds 2
$p2 = Get-Process -Id 4
$t2 = $p2.TotalProcessorTime
$sw.Stop()
$res['system_cpu_pct'] = [Math]::Round((($t2 - $t1).TotalMilliseconds / ($sw.ElapsedMilliseconds * [Environment]::ProcessorCount)) * 100, 2)

# 4. Interactive user task for TabTip & capture
$out = 'C:\elish\screen_kb_p2f_interactive.png'
Remove-Item $out -Force -ErrorAction SilentlyContinue

$userTask = @'
# Kill old TextInputHost and TabTip
Stop-Process -Name TextInputHost, TabTip -Force -EA SilentlyContinue
Start-Sleep -Seconds 1

# Launch TabTip in user session
Start-Process "C:\Program Files\Common Files\microsoft shared\ink\TabTip.exe" -EA SilentlyContinue
Start-Sleep -Seconds 4

Add-Type -AssemblyName System.Windows.Forms, System.Drawing

# Send Alt+Shift twice to dynamically cycle language layout
[System.Windows.Forms.SendKeys]::SendWait("%+{SHIFT}")
Start-Sleep -Milliseconds 1000
[System.Windows.Forms.SendKeys]::SendWait("%+{SHIFT}")
Start-Sleep -Milliseconds 1000

# Capture high-DPI full screen
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class DpiUtil3 {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[DpiUtil3]::SetProcessDPIAware() | Out-Null
Start-Sleep -Milliseconds 500

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\screen_kb_p2f_interactive.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
'@

$userTask | Set-Content -Encoding UTF8 'C:\elish\cap_interactive.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_interactive.ps1'
Register-ScheduledTask -TaskName 'elish-cap-p2f-int' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-cap-p2f-int'

for ($i = 0; $i -lt 30; $i++) {
    if (Test-Path $out) { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-cap-p2f-int' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\cap_interactive.ps1' -Force -ErrorAction SilentlyContinue

$res['screenshot_captured'] = Test-Path $out
if ($res['screenshot_captured']) {
    $res['screenshot_bytes'] = (Get-Item $out).Length
}

$res | ConvertTo-Json | Set-Content 'C:\elish\test_kb_interactive_result.json'
$res | ConvertTo-Json
