$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag = 'elish-explorer-ab-' + [Guid]::NewGuid().ToString('N')
$base = "C:\Games\$tag"
$body = @'
$ErrorActionPreference = 'Stop'
try {
    Add-Type @"
using System;
using System.Collections.Generic;
using System.Text;
using System.Runtime.InteropServices;
public static class ExplorerProbe {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr h, uint msg, UIntPtr w, IntPtr l, uint flags, uint timeout, out UIntPtr result);
    public static string Class(IntPtr h) { var s=new StringBuilder(256); GetClassName(h,s,s.Capacity); return s.ToString(); }
    public static string Title(IntPtr h) { var s=new StringBuilder(256); GetWindowText(h,s,s.Capacity); return s.ToString(); }
    public static bool Responds(IntPtr h) { UIntPtr r; return SendMessageTimeout(h,0,UIntPtr.Zero,IntPtr.Zero,2,150,out r)!=IntPtr.Zero; }
    public static IntPtr[] Windows() {
        var list=new List<IntPtr>();
        EnumWindows(delegate(IntPtr h, IntPtr l) { if(IsWindowVisible(h) && Class(h)=="CabinetWClass") list.Add(h); return true; },IntPtr.Zero);
        return list.ToArray();
    }
}
"@
    function Open-Case($label,$target) {
        $prior = @{}
        foreach ($window in [ExplorerProbe]::Windows()) { $prior[$window] = [ExplorerProbe]::Title($window) }
        $clock = [Diagnostics.Stopwatch]::StartNew()
        Start-Process -FilePath "$env:WINDIR\explorer.exe" -ArgumentList "/n,$target"
        $shown = $null
        $ready = $null
        $existing = $null
        $fg = $null
        $timeouts = 0
        $title = ''
        while ($clock.ElapsedMilliseconds -lt 6500) {
            foreach ($window in [ExplorerProbe]::Windows()) {
                $name = [ExplorerProbe]::Title($window)
                $targetTitle = $name -match $(if ($label -eq 'local') { '^Windows(?:$|\s+[-–—])' } else { 'Этот компьютер|This PC' })
                if (-not $prior.ContainsKey($window) -or $name -ne $prior[$window]) {
                    if ($null -eq $shown) { $shown = $clock.ElapsedMilliseconds }
                    $responds = [ExplorerProbe]::Responds($window)
                    if (-not $responds) { $timeouts++ }
                    if ($targetTitle) {
                        $title = $name
                        if ($responds) { $ready = $clock.ElapsedMilliseconds; $fg = $window -eq [ExplorerProbe]::GetForegroundWindow(); break }
                    }
                } elseif ($targetTitle -and $null -eq $existing -and [ExplorerProbe]::Responds($window)) {
                    $existing = $clock.ElapsedMilliseconds
                }
            }
            if ($null -ne $ready) { break }
            Start-Sleep -Milliseconds 80
        }
        [pscustomobject]@{ Case=$label; WindowMs=$shown; ExpectedTitleRespondsMs=$ready; ExistingRespondsMs=$existing; Foreground=$fg; MessageTimeouts=$timeouts; Title=$title }
    }
    $rows = @(
        Open-Case 'local' 'C:\Windows'
        Open-Case 'this-pc' 'shell:MyComputerFolder'
    )
    $json = $rows | ConvertTo-Json -Compress
} catch {
    $json = [pscustomobject]@{ Error = $_.Exception.Message } | ConvertTo-Json -Compress
}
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
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 35)
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 80 -and -not (Test-Path -LiteralPath "$base.json"); $i++) { Start-Sleep -Milliseconds 250 }
    if (-not (Test-Path -LiteralPath "$base.json")) { throw 'Test did not return results' }
    Get-Content -LiteralPath "$base.json" -Raw -Encoding UTF8
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in "$base.vbs","$base.tmp","$base.json") {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
