$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag = 'elish-animation-restore-' + [Guid]::NewGuid().ToString('N')
$base = "C:\Games\$tag"
$body = @'
$ErrorActionPreference='Stop'
try {
    Add-Type @"
using System; using System.Runtime.InteropServices; using System.ComponentModel;
public static class AnimRestore {
    [DllImport("user32.dll",EntryPoint="SystemParametersInfoW",SetLastError=true)]
    static extern bool Read(uint a,uint p,out uint x,uint f);
    [DllImport("user32.dll",EntryPoint="SystemParametersInfoW",SetLastError=true)]
    static extern bool Write(uint a,uint p,IntPtr x,uint f);
    public static bool Get() { uint x; if(!Read(0x1042,0,out x,0)) throw new Win32Exception(); return x!=0; }
    public static void Enable() { if(!Write(0x1043,0,new IntPtr(1),0)) throw new Win32Exception(); }
}
"@
    $before=[AnimRestore]::Get()
    if (-not $before) { [AnimRestore]::Enable() }
    $after=[AnimRestore]::Get()
    if (-not $after) { throw 'Animation restoration readback failed' }
    $line="ANIMATION_RESTORE_OK BEFORE=$before AFTER=$after TIME=$([DateTimeOffset]::Now.ToString('o'))"
} catch { $line="ANIMATION_RESTORE_ERROR $($_.Exception.Message)" }
[IO.File]::WriteAllText('__BASE__.tmp',$line)
[IO.File]::Move('__BASE__.tmp','__BASE__.txt')
'@.Replace('__BASE__',$base)
$enc=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
$vbs='Set sh = CreateObject("WScript.Shell")' + "`r`n" + ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $enc)
[IO.File]::WriteAllText("$base.vbs",$vbs,[Text.Encoding]::ASCII)
$registered=$false
try {
    $action=New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $base.vbs"
    $principal=New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
    $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered=$true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 45 -and -not (Test-Path -LiteralPath "$base.txt"); $i++) { Start-Sleep -Milliseconds 250 }
    $result=Get-Content -LiteralPath "$base.txt" -Raw
    $result
    if ($result -notmatch '^ANIMATION_RESTORE_OK\b') { throw 'Restoration not verified' }
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in "$base.vbs","$base.tmp","$base.txt") {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
