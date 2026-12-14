param([ValidateSet('Apply','Rollback')][string]$Mode='Apply')
$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag='elish-transparency-' + [Guid]::NewGuid().ToString('N')
$base="C:\Games\$tag"
$body=@'
$ErrorActionPreference='Stop'
try {
    $subkey='Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
    $journal='C:\Games\elish-transparency-rollback-20261125.json'
    $name='EnableTransparency'
    $key=[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($subkey,$true)
    if (-not $key) { throw 'Missing Personalize settings' }
    try {
        if ($name -notin $key.GetValueNames() -or $key.GetValueKind($name) -ne [Microsoft.Win32.RegistryValueKind]::DWord) {
            throw 'Unexpected setting; nothing changed'
        }
        $before=[int]$key.GetValue($name)
        if ($before -notin 0,1) { throw 'Unexpected display setting value' }
        if ('__MODE__' -eq 'Apply') {
            $target=0
            if ($before -eq 1) {
                $data=[pscustomobject]@{ Original=1; Name=$name; User=$env:USERNAME; Host=$env:COMPUTERNAME } | ConvertTo-Json -Compress
                $file=[IO.File]::Open($journal,[IO.FileMode]::CreateNew)
                try {
                    $bytes=[Text.Encoding]::UTF8.GetBytes($data)
                    $file.Write($bytes,0,$bytes.Length)
                } finally { $file.Dispose() }
            }
        } else {
            $saved=Get-Content -LiteralPath $journal -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($saved.Name -ne $name -or $saved.Original -ne 1 -or $saved.User -ne $env:USERNAME -or $saved.Host -ne $env:COMPUTERNAME) {
                throw 'Rollback data does not match this session'
            }
            $target=1
        }
        if ($before -ne $target) {
            $key.SetValue($name,$target,[Microsoft.Win32.RegistryValueKind]::DWord)
            $key.Flush()
        }
        $after=[int]$key.GetValue($name)
        if ($after -ne $target) { throw 'Settings readback mismatch' }
    } finally { $key.Dispose() }
    $notified=$null
    if ($before -ne $after) {
        Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class ElishThemeNotice {
    [DllImport("user32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern IntPtr SendMessageTimeout(IntPtr hwnd,uint msg,UIntPtr wParam,string lParam,uint flags,uint timeout,out UIntPtr result);
    public static bool Notify() { UIntPtr v; return SendMessageTimeout(new IntPtr(0xffff),0x1a,UIntPtr.Zero,"ImmersiveColorSet",2,120,out v)!=IntPtr.Zero; }
}
"@
        $notified=[ElishThemeNotice]::Notify()
    }
    $line=[pscustomobject]@{ Status='OK'; Mode='__MODE__'; Before=$before; After=$after; Broadcast=$notified; Time=[DateTimeOffset]::Now.ToString('o') } | ConvertTo-Json -Compress
} catch { $line=[pscustomobject]@{ Status='ERROR'; Error=$_.Exception.Message } | ConvertTo-Json -Compress }
[IO.File]::WriteAllText('__BASE__.tmp',$line)
[IO.File]::Move('__BASE__.tmp','__BASE__.json')
'@.Replace('__BASE__',$base).Replace('__MODE__',$Mode)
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
    for ($i=0; $i -lt 56 -and -not (Test-Path -LiteralPath "$base.json"); $i++) { Start-Sleep -Milliseconds 250 }
    $result=Get-Content -LiteralPath "$base.json" -Raw -Encoding UTF8
    $result
    if (($result | ConvertFrom-Json).Status -ne 'OK') { throw 'Transparency action not verified' }
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in "$base.vbs","$base.tmp","$base.json") {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
