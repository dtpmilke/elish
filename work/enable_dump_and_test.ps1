$dumpDir = "C:\elish\dumps"
New-Item -ItemType Directory -Force -Path $dumpDir | Out-Null
$reg = "HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\FlatOut2.exe"
New-Item -Path $reg -Force | Out-Null
Set-ItemProperty -Path $reg -Name "DumpFolder" -Value $dumpDir -Type ExpandString
Set-ItemProperty -Path $reg -Name "DumpCount" -Value 5 -Type DWord
Set-ItemProperty -Path $reg -Name "DumpType" -Value 1 -Type DWord

$log = "C:\elish\fo2_crash_test.log"
"Start $(Get-Date)" | Out-File $log -Encoding utf8
Get-Process FlatOut2 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

$code = @"
using System;
using System.Runtime.InteropServices;
public class Fo2Keys {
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
[Fo2Keys]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 300

# Press Start -> Profile -> Single Player -> Right (Quick Race) -> Enter x4
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x27); Start-Sleep -Milliseconds 700
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x0D); Start-Sleep -Milliseconds 1200
[Fo2Keys]::Tap(0x0D); Start-Sleep -Seconds 20

$p.Refresh()
if ($p.HasExited) {
    "EXITED! ExitCode=0x$($p.ExitCode.ToString('X8'))" | Add-Content $log
} else {
    "STILL ALIVE Responding=$($p.Responding) CPU=$($p.CPU)" | Add-Content $log
}
Get-ChildItem $dumpDir | Select-Object Name,Length,LastWriteTime | Out-String | Add-Content $log
