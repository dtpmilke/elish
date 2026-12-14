$ps = @'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class User32Util {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern IntPtr GetKeyboardLayout(uint idThread);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[User32Util]::SetProcessDPIAware() | Out-Null
$h = [User32Util]::GetForegroundWindow()
$pidVal = 0
$tid = [User32Util]::GetWindowThreadProcessId($h, [ref]$pidVal)
$kl = [User32Util]::GetKeyboardLayout($tid)
$langId = $kl.ToInt64() -band 0xFFFF

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save('C:\elish\cur_screen.png', [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()

@{
    ForegroundPID = $pidVal
    ForegroundTID = $tid
    KeyboardLayout = ("0x{0:X8}" -f $kl.ToInt64())
    LangID = ("0x{0:X4}" -f $langId)
    Processes = (Get-Process TextInputHost, TabTip, dwm, SystemSettings -EA SilentlyContinue | Select-Object Id, ProcessName)
} | ConvertTo-Json | Set-Content 'C:\elish\cur_state.json'
'@
$ps | Set-Content -Encoding UTF8 'C:\elish\check_state.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\check_state.ps1'
Register-ScheduledTask -TaskName 'elish-check-state' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-check-state'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'elish-check-state' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\check_state.ps1' -Force -ErrorAction SilentlyContinue
