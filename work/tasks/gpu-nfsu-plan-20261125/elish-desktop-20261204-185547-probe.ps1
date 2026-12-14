$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag = 'elish-focus-probe-' + [Guid]::NewGuid().ToString('N')
$base = "C:\Games\$tag"
$body = @'
$ErrorActionPreference='Stop'
try {
    Add-Type @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class FocusProbe {
  delegate bool Visitor(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(Visitor f, IntPtr l);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
  [DllImport("kernel32.dll")] static extern uint GetTickCount();
  [StructLayout(LayoutKind.Sequential)] struct LastInput { public uint Size; public uint Tick; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LastInput info);
  [StructLayout(LayoutKind.Explicit,Size=40)] struct Input64 {
    [FieldOffset(0)] public uint Type;
    [FieldOffset(8)] public ushort Vk;
    [FieldOffset(12)] public uint Flags;
  }
  [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count,Input64[] input,int size);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr h, uint msg, UIntPtr w, IntPtr l, uint flags, uint time, out UIntPtr result);
  public static uint Owner(IntPtr h) { uint pid; GetWindowThreadProcessId(h,out pid); return pid; }
  public static string Title(IntPtr h) { var s=new StringBuilder(256); GetWindowText(h,s,s.Capacity); return s.ToString(); }
  public static IntPtr[] Windows() {
    var list=new List<IntPtr>();
    EnumWindows(delegate(IntPtr h, IntPtr l) { if(IsWindowVisible(h) && !IsIconic(h)) list.Add(h); return true; },IntPtr.Zero);
    return list.ToArray();
  }
  public static bool Responds(IntPtr h) { UIntPtr r; return SendMessageTimeout(h,0,UIntPtr.Zero,IntPtr.Zero,2,150,out r)!=IntPtr.Zero; }
  public static bool IdleWithNoModifiers() {
    var last=new LastInput { Size=8 };
    if(!GetLastInputInfo(ref last) || unchecked(GetTickCount()-last.Tick)<10000) return false;
    foreach(int key in new [] {0x10,0x11,0x12,0x5b,0x5c})
      if((GetAsyncKeyState(key)&0x8000)!=0) return false;
    return true;
  }
  public static bool ActivateWithAlt(IntPtr h) {
    if(IntPtr.Size!=8 || (GetAsyncKeyState(0x12)&0x8000)!=0) return false;
    var down=new Input64 {Type=1,Vk=0x12,Flags=0};
    var up=new Input64 {Type=1,Vk=0x12,Flags=2};
    if(SendInput(1,new [] {down},40)!=1) return false;
    try { return SetForegroundWindow(h); }
    finally { if(SendInput(1,new [] {up},40)!=1) SendInput(1,new [] {up},40); }
  }
}
"@
    $here = (Get-Process -Id $PID).SessionId
    if ([FocusProbe]::IdleWithNoModifiers()) {
        if (-not (Get-Process -Name notepad -ErrorAction SilentlyContinue | Where-Object SessionId -eq $here)) {
            Start-Process -FilePath "$env:WINDIR\System32\notepad.exe"
            Start-Sleep -Seconds 3
        }
        Start-Process -FilePath "$env:WINDIR\explorer.exe" -ArgumentList "$env:WINDIR"
        Start-Sleep -Seconds 2
    }
    $notepadIds = @(Get-Process -Name notepad -ErrorAction SilentlyContinue | Where-Object SessionId -eq $here | Select-Object -ExpandProperty Id)
    $explorerIds = @(Get-Process -Name explorer | Where-Object SessionId -eq $here | Select-Object -ExpandProperty Id)
    $state = [FocusProbe]::GetForegroundWindow()
    $stateOwner = [FocusProbe]::Owner($state)
    $notepad = [FocusProbe]::Windows() | Where-Object { [FocusProbe]::Owner($_) -in $notepadIds -and [FocusProbe]::Title($_) } | Select-Object -First 1
    $explorer = [FocusProbe]::Windows() | Where-Object { [FocusProbe]::Owner($_) -in $explorerIds -and [FocusProbe]::Title($_) -match '^Windows(?:$|\s+[-–—])' } | Select-Object -First 1
    $rows = [Collections.Generic.List[object]]::new()
    $idle = [FocusProbe]::IdleWithNoModifiers()
    if ($notepad -and $explorer -and $idle) {
        $shell = New-Object -ComObject WScript.Shell
        for ($round=1; $round -le 4; $round++) {
            foreach ($label in 'notepad','explorer') {
                $h = if ($label -eq 'notepad') { $notepad } else { $explorer }
                $utc = [DateTimeOffset]::Now.ToString('o')
                $clock = [Diagnostics.Stopwatch]::StartNew()
                $before = [FocusProbe]::GetForegroundWindow()
                $accepted = [FocusProbe]::SetForegroundWindow($h)
                $fallback = $false
                if (-not $accepted -and $before -ne $h) {
                    $fallback = [bool]$shell.AppActivate([int][FocusProbe]::Owner($h))
                }
                $alt = $false
                if ([FocusProbe]::GetForegroundWindow() -ne $h -and -not $accepted) {
                    $alt = [FocusProbe]::ActivateWithAlt($h)
                }
                while ([FocusProbe]::GetForegroundWindow() -ne $h -and $clock.ElapsedMilliseconds -lt 1400) { Start-Sleep -Milliseconds 35 }
                $focused = [FocusProbe]::GetForegroundWindow() -eq $h
                $focusMs = $null
                if ($focused) { $focusMs = $clock.ElapsedMilliseconds }
                $msg = [Diagnostics.Stopwatch]::StartNew()
                $response = [FocusProbe]::Responds($h)
                $rows.Add([pscustomobject]@{
                    Round=$round; Target=$label; Time=$utc; PID=[FocusProbe]::Owner($h); WasFocused=$before -eq $h
                    RequestAccepted=$accepted; AppActivateAccepted=$fallback; AltActivationAccepted=$alt; FocusConfirmed=$focused; FocusMs=$focusMs; MessageOK=$response; MessageMs=$msg.ElapsedMilliseconds
                })
                if (-not $focused) { break }
                Start-Sleep -Milliseconds 500
            }
            if (-not $rows[$rows.Count-1].FocusConfirmed) { break }
        }
        $current = [FocusProbe]::GetForegroundWindow()
        if ($current -ne $state -and ($current -eq $notepad -or $current -eq $explorer) -and [FocusProbe]::Owner($state) -eq $stateOwner) {
            [FocusProbe]::SetForegroundWindow($state) | Out-Null
        }
    }
    $json = [pscustomobject]@{ Time=[DateTimeOffset]::Now.ToString('o'); NotepadFound=[bool]$notepad; ExplorerFound=[bool]$explorer; IdleGate=$idle; Samples=$rows.ToArray() } | ConvertTo-Json -Depth 5 -Compress
} catch { $json = [pscustomobject]@{ Error=$_.Exception.Message } | ConvertTo-Json -Compress }
[IO.File]::WriteAllText('__BASE__.tmp',$json,[Text.Encoding]::UTF8)
[IO.File]::Move('__BASE__.tmp','__BASE__.json')
'@.Replace('__BASE__',$base)
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
$vbs = 'Set sh = CreateObject("WScript.Shell")' + "`r`n" +
    ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $enc)
[IO.File]::WriteAllText("$base.vbs",$vbs,[Text.Encoding]::ASCII)
$registered = $false
try {
    $action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $base.vbs"
    $principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 25)
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 64 -and -not (Test-Path -LiteralPath "$base.json"); $i++) { Start-Sleep -Milliseconds 250 }
    if (-not (Test-Path -LiteralPath "$base.json")) { throw 'Focus probe did not return results' }
    Get-Content -LiteralPath "$base.json" -Raw -Encoding UTF8
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in "$base.vbs","$base.tmp","$base.json") {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
