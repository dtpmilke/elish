$log = "C:\elish\fo2_probe.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8

# Restore 2560x1600 device.cfg
$cfg = "C:\Games\FlatOut 2\Savegame\device.cfg"
if (Test-Path "$cfg.bak2560") {
    Copy-Item "$cfg.bak2560" $cfg -Force
    "Restored device.cfg 2560x1600" | Add-Content $log
}

Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

$code = @"
using System;
using System.Runtime.InteropServices;
public class Fo2P {
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
    [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint uCode, uint uMapType);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    public static void Tap(byte vk) {
        byte scan = (byte)MapVirtualKey(vk, 0);
        uint ext = (vk == 0x25 || vk == 0x26 || vk == 0x27 || vk == 0x28) ? 1u : 0u;
        keybd_event(vk, scan, ext, UIntPtr.Zero);
        System.Threading.Thread.Sleep(80);
        keybd_event(vk, scan, ext | 2u, UIntPtr.Zero);
    }
}
"@
Add-Type -TypeDefinition $code

$p = Start-Process -FilePath "C:\Games\FlatOut 2\FlatOut2.exe" -WorkingDirectory "C:\Games\FlatOut 2" -PassThru
Start-Sleep -Seconds 15
$p.Refresh()
if ($p.HasExited) { "Early exit 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }
try { $p.ProcessorAffinity = [IntPtr]240; $p.PriorityClass = 'High' } catch {}
[Fo2P]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300

# Press Start -> Profile -> Single Player -> Right (Quick Race) -> Forest -> Timberlands 1 -> Car -> Start
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x27); Start-Sleep -Milliseconds 700
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2P]::Tap(0x0D); Start-Sleep -Seconds 20

$p.Refresh()
if ($p.HasExited) { "Exited at +20s 0x$($p.ExitCode.ToString('X8'))" | Add-Content $log; exit }

"Running fo2_threads.exe..." | Add-Content $log
& C:\elish\fo2_threads.exe --dump | Out-File C:\elish\fo2_threads.txt -Encoding utf8
Start-Sleep -Seconds 2
"=== Sample 2 ===" | Add-Content C:\elish\fo2_threads.txt
& C:\elish\fo2_threads.exe | Add-Content C:\elish\fo2_threads.txt
"Done $(Get-Date)" | Add-Content $log
