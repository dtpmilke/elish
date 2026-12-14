$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

$focusCode = @'
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinFocus {
    public delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    public static string FocusPid(uint target) {
        string info = "";
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == target) {
                RECT r; GetWindowRect(h, out r);
                info += "h=" + h + " vis=" + IsWindowVisible(h) + " rect=" + r.L + "," + r.T + "," + r.R + "," + r.B + "; ";
                if (r.R - r.L > 100) {
                    ShowWindow(h, 9); // SW_RESTORE
                    SetForegroundWindow(h);
                }
            }
            return true;
        }, IntPtr.Zero);
        return info;
    }
}
"@
$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    $res = [WinFocus]::FocusPid([uint32]$p.Id)
    $res | Set-Content C:\elish\focus_out.txt
}
Start-Sleep -Seconds 2
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("{ESC}")
Start-Sleep -Seconds 1
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
Start-Sleep -Seconds 2
'@
[IO.File]::WriteAllText("C:\elish\do_focus.ps1", $focusCode, [Text.Encoding]::ASCII)
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_focus.ps1'
Register-ScheduledTask -TaskName 'do_focus' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'do_focus'
for ($i = 0; $i -lt 15; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'do_focus').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'do_focus' -Confirm:$false -EA SilentlyContinue | Out-Null

Write-Host "=== Focus info ==="
if (Test-Path C:\elish\focus_out.txt) { Get-Content C:\elish\focus_out.txt }
Write-Host "=== GTA Process ==="
Get-Process -Name 'gta-vc' -EA SilentlyContinue | Format-Table Id, CPU, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB)}}, MainWindowTitle, Responding -AutoSize

# Capture screenshot
$actCap = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live' -Action $actCap -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live'
for ($i = 0; $i -lt 12; $i++) { Start-Sleep 1; if ((Get-ScheduledTask -TaskName 'cap_live').State -eq 'Ready') { break } }
Unregister-ScheduledTask -TaskName 'cap_live' -Confirm:$false -EA SilentlyContinue | Out-Null
$fi = Get-Item C:\elish\vc_live.png -EA SilentlyContinue
Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
