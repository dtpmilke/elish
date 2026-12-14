param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GamePid,
    [Parameter(Mandatory)][ValidateSet('Escape','Enter','Down','Up','Left','Right')][string[]]$Keys
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$remote = Join-Path $PSScriptRoot "nfsu-direct-$([guid]::NewGuid().ToString('N')).remote.ps1"
$vk = @{ Escape='0x1B,0x01'; Enter='0x0D,0x1C'; Down='0x28,0x50'; Up='0x26,0x48'; Left='0x25,0x4B'; Right='0x27,0x4D' }
$keyLines = @($Keys | ForEach-Object {
    $parts = $vk[$_].Split(',')
    "[Ui]::keybd_event([byte]{0},[byte]{1},0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 120; [Ui]::keybd_event([byte]{0},[byte]{1},2,[UIntPtr]::Zero); Start-Sleep -Milliseconds 900" -f $parts[0],$parts[1]
}) -join "`r`n"
$source = @"
`$ErrorActionPreference='Stop'
if (`$env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
`$game=Get-Process -Id $GamePid
if (`$game.Path -ne 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe' -or `$game.SessionId -ne 1) { throw 'Unexpected game process' }
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Ui {
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extra);
 [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
}
'@
`$hwnd=`$game.MainWindowHandle
`$shell = New-Object -ComObject WScript.Shell
[void]`$shell.AppActivate($GamePid)
Start-Sleep -Milliseconds 700
[Ui]::SetCursorPos(408,466) | Out-Null
[Ui]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
[Ui]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
Start-Sleep -Milliseconds 300
if (`$hwnd -ne [IntPtr]::Zero) {
    [Ui]::ShowWindow(`$hwnd,9) | Out-Null
    [Ui]::SetForegroundWindow(`$hwnd) | Out-Null
}
[Ui]::SetCursorPos(800,220) | Out-Null
[Ui]::mouse_event(2,0,0,0,[UIntPtr]::Zero)
[Ui]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
Start-Sleep -Milliseconds 300
$keyLines
'NFSU_DIRECT_INPUT_DISPATCHED PID=$GamePid HWND=' + `$hwnd
"@
$source | Set-Content -LiteralPath $remote -Encoding utf8
try {
    & powershell -NoProfile -File (Join-Path $root 'tools/remote-ps.ps1') -ScriptPath $remote -Address $Address
    if ($LASTEXITCODE -ne 0) { throw "Direct input failed ($LASTEXITCODE)" }
} finally { Remove-Item -LiteralPath $remote -ErrorAction SilentlyContinue }
