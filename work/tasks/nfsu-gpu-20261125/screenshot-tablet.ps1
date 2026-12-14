$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$task = 'elish-capture-' + [Guid]::NewGuid().ToString('N')
$png = "C:\Games\$task.png"
$launcher = "C:\Games\$task.vbs"
$payload = @'
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type 'using System.Runtime.InteropServices; public static class CaptureDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
[CaptureDpi]::SetProcessDPIAware() | Out-Null
$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp=[Drawing.Bitmap]::new($b.Width,$b.Height)
try {
    $g=[Drawing.Graphics]::FromImage($bmp)
    try {
        $g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size)
        $bmp.Save('__PNG__.tmp',[Drawing.Imaging.ImageFormat]::Png)
        [IO.File]::Move('__PNG__.tmp','__PNG__')
    } finally { $g.Dispose() }
} finally { $bmp.Dispose() }
'@.Replace('__PNG__',$png)
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($payload))
$vbs = 'Set sh = CreateObject("WScript.Shell")' + "`r`n" +
    ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $enc)
[IO.File]::WriteAllText($launcher, $vbs, [Text.Encoding]::ASCII)
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $launcher"
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 30)
$registered = $false
try {
    Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $task
    for ($i=0; $i -lt 48 -and -not (Test-Path -LiteralPath $png); $i++) { Start-Sleep -Milliseconds 250 }
    if (-not (Test-Path -LiteralPath $png)) {
        throw "Screenshot unavailable, task result $((Get-ScheduledTaskInfo -TaskName $task).LastTaskResult)"
    }
    'PNG_BASE64=' + [Convert]::ToBase64String([IO.File]::ReadAllBytes($png))
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $task -Confirm:$false }
    foreach ($file in $png,"$png.tmp",$launcher) {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
