$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$game=Get-CimInstance Win32_Process -Filter "Name='Speed.exe' AND ProcessId=10248"
if (!$game -or $game.ExecutablePath -ne 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe') { throw 'Expected NFSU process no longer running' }
$tag='elish-nfsu-input-' + [Guid]::NewGuid().ToString('N')
$base="C:\Games\$tag"
$body=@'
$ErrorActionPreference='Stop'
try {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class NfsInput {
  [StructLayout(LayoutKind.Explicit, Size=40)] public struct Input {
    [FieldOffset(0)] public uint Type;
    [FieldOffset(10)] public ushort Scan;
    [FieldOffset(12)] public uint Flags;
  }
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern uint MapVirtualKey(uint key, uint mapType);
  [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count, Input[] input, int size);
  public static uint ForegroundPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid); return pid; }
  public static bool Key(uint vk, bool up) {
    var row=new Input {Type=1,Scan=(ushort)(MapVirtualKey(vk,4)&255),Flags=(uint)(8 | (up?2:0) | (vk>=37 && vk<=40?1:0))};
    return row.Scan!=0 && SendInput(1,new []{row},Marshal.SizeOf(typeof(Input)))==1;
  }
}
"@
    $keep=$true
    $timeline=@()
    foreach ($action in (ConvertFrom-Json '[{"Key":13,"HoldMs":110,"PauseMs":500}]')) {
        $key=[uint32]$action.Key
        if ([NfsInput]::ForegroundPid() -ne 10248) { throw "NFSU foreground lost to PID $([NfsInput]::ForegroundPid())" }
        $at=[DateTimeOffset]::Now
        if (![NfsInput]::Key($key,$false)) { throw "Could not press key $key" }
        try {
            $clock=[Diagnostics.Stopwatch]::StartNew()
            while ($clock.ElapsedMilliseconds -lt [int]$action.HoldMs) {
                if ([NfsInput]::ForegroundPid() -ne 10248) { throw 'NFSU foreground lost during input' }
                Start-Sleep -Milliseconds 50
            }
        } finally { [void][NfsInput]::Key($key,$true) }
        $timeline+=@{Key=$key;At=$at.ToString('o');HoldMs=$clock.ElapsedMilliseconds}
        Start-Sleep -Milliseconds ([int]$action.PauseMs)
    }
    $result=@{Input=$timeline}
} catch { $result=@{Error=$_.Exception.Message} }
[IO.File]::WriteAllText('__BASE__.tmp',($result | ConvertTo-Json -Compress -Depth 4),[Text.Encoding]::UTF8)
[IO.File]::Move('__BASE__.tmp','__BASE__.json')
'@.Replace('__BASE__',$base)
$enc=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
$vbs='Set sh = CreateObject("WScript.Shell")' + [Environment]::NewLine + ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $enc)
[IO.File]::WriteAllText("$base.vbs",$vbs,[Text.Encoding]::ASCII)
$action=New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $base.vbs"
$principal=New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 90)
$registered=$false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered=$true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 320 -and !(Test-Path -LiteralPath "$base.json"); $i++) { Start-Sleep -Milliseconds 250 }
    if (!(Test-Path -LiteralPath "$base.json")) { throw "No NFSU input response; task result $((Get-ScheduledTaskInfo -TaskName $tag).LastTaskResult)" }
    Get-Content -LiteralPath "$base.json" -Raw
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($p in "$base.vbs","$base.tmp","$base.json") { if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p } }
}
