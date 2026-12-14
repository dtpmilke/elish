Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class Wake {
  [DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
}
"@
[Wake]::SetThreadExecutionState(0x80000003) | Out-Null
[Wake]::keybd_event(0x11, 0, 0, [UIntPtr]::Zero) # Ctrl down
[Wake]::keybd_event(0x11, 0, 2, [UIntPtr]::Zero) # Ctrl up
Start-Sleep -Milliseconds 600
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\cap_live.ps1
