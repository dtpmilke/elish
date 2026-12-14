param([Parameter(Mandatory)][ValidateSet('A','B','R')][string]$Phase)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag = 'elish-cache-settings-' + [Guid]::NewGuid().ToString('N')
$result = Join-Path $PSScriptRoot "$Phase-settings.png"
$launcher = Join-Path $PSScriptRoot "$tag.vbs"
$bodyFile = Join-Path $PSScriptRoot "$tag.ps1"
$captureError = Join-Path $PSScriptRoot "$tag.error"
if (Test-Path -LiteralPath $result) { throw "Existing screenshot: $result" }
$payload = @'
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class CacheScreen {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr window, int command);
  [DllImport("user32.dll")] public static extern void mouse_event(uint flags, int dx, int dy, int data, UIntPtr info);
}
"@
[CacheScreen]::SetProcessDPIAware() | Out-Null
Start-Process 'ms-settings:'
Start-Sleep -Seconds 6
$active = [CacheScreen]::GetForegroundWindow()
[uint32]$owner = 0
[CacheScreen]::GetWindowThreadProcessId($active, [ref]$owner) | Out-Null
if ((Get-Process -Id $owner).ProcessName -notin 'SystemSettings','ApplicationFrameHost') {
    $shell = New-Object -ComObject WScript.Shell
    $session = (Get-Process -Id $PID).SessionId
    $windows = Get-Process -Name SystemSettings,ApplicationFrameHost -ErrorAction SilentlyContinue |
        Where-Object {$_.SessionId -eq $session -and $_.MainWindowHandle -ne [IntPtr]::Zero}
    foreach ($window in $windows) { if ($shell.AppActivate($window.Id)) { break } }
    Start-Sleep -Seconds 2
    $active = [CacheScreen]::GetForegroundWindow()
    [CacheScreen]::GetWindowThreadProcessId($active, [ref]$owner) | Out-Null
}
if ((Get-Process -Id $owner).ProcessName -notin 'SystemSettings','ApplicationFrameHost') { throw 'Settings is not foreground' }
[CacheScreen]::ShowWindow($active, 3) | Out-Null
Start-Sleep -Seconds 1
if ([CacheScreen]::GetForegroundWindow() -ne $active) { throw 'Settings lost focus' }
$b = [Windows.Forms.Screen]::PrimaryScreen.Bounds
$cursor = [Windows.Forms.Cursor]::Position
try {
    [Windows.Forms.Cursor]::Position = [Drawing.Point]::new($b.X + [int]($b.Width * 0.7), $b.Y + [int]($b.Height * 0.65))
    1..6 | ForEach-Object {
        if ([CacheScreen]::GetForegroundWindow() -ne $active) { throw 'Settings lost focus' }
        [CacheScreen]::mouse_event(0x800, 0, 0, -720, [UIntPtr]::Zero)
        Start-Sleep -Milliseconds 180
    }
} finally { [Windows.Forms.Cursor]::Position = $cursor }
Start-Sleep -Seconds 2
if ([CacheScreen]::GetForegroundWindow() -ne $active) { throw 'Settings lost focus before capture' }
$bitmap = [Drawing.Bitmap]::new($b.Width, $b.Height)
try {
    $graphics = [Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.CopyFromScreen($b.Location, [Drawing.Point]::Empty, $b.Size)
        $bitmap.Save('__OUT__.tmp', [Drawing.Imaging.ImageFormat]::Png)
        [IO.File]::Move('__OUT__.tmp', '__OUT__')
    } finally { $graphics.Dispose() }
} finally { $bitmap.Dispose() }
'@.Replace('__OUT__', $result)
[IO.File]::WriteAllText($bodyFile,$payload,[Text.Encoding]::UTF8)
$loader = "try { & ([scriptblock]::Create([IO.File]::ReadAllText('$bodyFile'))) } catch { [IO.File]::WriteAllText('$captureError', `$_.Exception.Message); exit 1 }"
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($loader))
$command = 'WScript.Quit CreateObject("Wscript.Shell").Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $encoded
[IO.File]::WriteAllText($launcher, $command, [Text.Encoding]::ASCII)
$registered = $false
try {
    $action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $launcher"
    $principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 50)
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($i = 0; $i -lt 125 -and !(Test-Path -LiteralPath $result) -and !(Test-Path -LiteralPath $captureError); $i++) {
        Start-Sleep -Milliseconds 300
    }
    if (Test-Path -LiteralPath $captureError) { throw (Get-Content -LiteralPath $captureError -Raw) }
    if (!(Test-Path -LiteralPath $result)) { throw "No screenshot, task result $((Get-ScheduledTaskInfo -TaskName $tag).LastTaskResult)" }
    "PNG_SHA256=$((Get-FileHash -LiteralPath $result).Hash)"
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    foreach ($file in $launcher,$bodyFile,$captureError,"$result.tmp") {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}
