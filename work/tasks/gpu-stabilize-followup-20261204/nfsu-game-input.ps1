$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$gamePid = [int]'__ELISH_GAME_PID__'
$key = '__ELISH_GAME_KEY__'
$heldMilliseconds = [int]'__ELISH_GAME_HOLD__'
$keys = @{ Enter='1c'; Escape='01'; Up='e048'; Down='e050'; Left='e04b'; Right='e04d' }
if (!$keys.ContainsKey($key) -or $heldMilliseconds -lt 80 -or $heldMilliseconds -gt 5000) { throw 'Invalid game input' }
$gamePath = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$game = Get-CimInstance Win32_Process -Filter "ProcessId=$gamePid"
if ($game.ExecutablePath -ne $gamePath -or $game.SessionId -lt 1) { throw 'Expected the interactive NFSU process' }

$tag = 'elish-nfsu-input-' + [guid]::NewGuid().ToString('N')
$launcher = "C:\Games\$tag.vbs"
$script = "C:\Games\$tag.ps1"
$result = "C:\Games\$tag.result"
$body = @'
$ErrorActionPreference = 'Stop'
try {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
using System.Threading;
public static class NfsuInput {
    [StructLayout(LayoutKind.Explicit, Size=40)] struct Input64 {
        [FieldOffset(0)] public uint Type;
        [FieldOffset(10)] public ushort Scan;
        [FieldOffset(12)] public uint Flags;
    }
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll", SetLastError=true)] static extern uint SendInput(uint count, Input64[] input, int size);

    public static uint Foreground() {
        uint pid;
        GetWindowThreadProcessId(GetForegroundWindow(), out pid);
        return pid;
    }

    public static bool Press(uint pid, ushort code, int milliseconds) {
        if (IntPtr.Size != 8 || Foreground() != pid) return false;
        foreach (int modifier in new[] { 0x10, 0x11, 0x12, 0x5b, 0x5c }) {
            if ((GetAsyncKeyState(modifier) & 0x8000) != 0) return false;
        }
        var down = new Input64 { Type=1, Scan=(ushort)(code & 0xff), Flags=(uint)((code > 0xff ? 1 : 0) | 8) };
        var up = down;
        up.Flags |= 2;
        if (SendInput(1, new[] { down }, 40) != 1) return false;
        try {
            for (int elapsed = 0; elapsed < milliseconds && Foreground() == pid; elapsed += 40) Thread.Sleep(40);
        } finally {
            if (SendInput(1, new[] { up }, 40) != 1) SendInput(1, new[] { up }, 40);
        }
        return true;
    }
}
"@
    $gameId = __PID__
    $process = Get-Process -Id $gameId
    if ($process.StartTime.ToUniversalTime().Ticks -ne __START_TICKS__) { throw 'Game process has changed' }
    if ([NfsuInput]::Foreground() -ne $gameId) {
        $shell = New-Object -ComObject WScript.Shell
        [void]$shell.AppActivate($gameId)
        Start-Sleep -Milliseconds 300
    }
    if (![NfsuInput]::Press($gameId, [Convert]::ToUInt16('__SCAN__',16), __HOLD__)) { throw 'Focused game did not accept input' }
    [IO.File]::WriteAllText('__RESULT__','NFSU_INPUT_OK PID=__PID__ KEY=__KEY__ HOLD_MS=__HOLD__')
} catch {
    [IO.File]::WriteAllText('__RESULT__', 'NFSU_INPUT_ERROR=' + $_.Exception.Message)
}
'@
$startTicks = (Get-Process -Id $gamePid).StartTime.ToUniversalTime().Ticks.ToString()
$body = $body.Replace('__PID__', [string]$gamePid).Replace('__START_TICKS__', $startTicks).Replace('__SCAN__', $keys[$key]).Replace('__HOLD__', [string]$heldMilliseconds).Replace('__RESULT__',$result).Replace('__KEY__',$key)
[IO.File]::WriteAllText($script,$body,[Text.Encoding]::ASCII)
$loader = "try { & ([scriptblock]::Create([IO.File]::ReadAllText('$script'))) } catch { [IO.File]::WriteAllText('$result', 'NFSU_INPUT_ERROR=' + `$_.Exception.Message) }"
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($loader))
$vbs = 'Set sh = CreateObject("WScript.Shell")' + "`r`n" +
    ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $encoded)
[IO.File]::WriteAllText($launcher,$vbs,[Text.Encoding]::ASCII)
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $launcher"
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 45)
$registered = $false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($attempt = 0; $attempt -lt 120 -and !(Test-Path -LiteralPath $result); $attempt++) {
        Start-Sleep -Milliseconds 250
    }
    if (!(Test-Path -LiteralPath $result)) {
        throw "Game input did not report a result. Task code: $((Get-ScheduledTaskInfo -TaskName $tag).LastTaskResult)"
    }
    $answer = Get-Content -LiteralPath $result -Raw
    if ($answer -notlike 'NFSU_INPUT_OK*') { throw $answer }
    $answer
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in $launcher,$script,$result) {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
