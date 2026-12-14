param([string]$FocusScript)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$wpr = (Get-Command wpr.exe).Source
$variant = if ($FocusScript) { '-driven' } else { '' }
$etl = "C:\Games\elish-explorer-animation-ab$variant-20261125.etl"
$driveFocus = $null
if ($FocusScript) {
    if ($FocusScript -notmatch '^C:\\Games\\elish-ab-focus-\d{14}-\d+\.ps1$') { throw 'Unexpected diagnostic script path' }
    $driveFocus = [scriptblock]::Create((Get-Content -LiteralPath $FocusScript -Raw -Encoding UTF8))
}
if (Test-Path -LiteralPath $etl) { throw 'Existing trace will not be overwritten' }
$status = & $wpr -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'Recording state not idle' }
$tag = 'elish-animation-ab-' + [Guid]::NewGuid().ToString('N')
$base = "C:\Games\$tag"
$body = @'
$ErrorActionPreference='Stop'
function Mark($name,$value) { Add-Content -LiteralPath '__BASE__.log' -Encoding UTF8 -Value "$([DateTimeOffset]::Now.ToString('o')) $name=$value" }
try {
    Add-Type @"
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class ElishAnimation {
  [DllImport("user32.dll",EntryPoint="SystemParametersInfoW",SetLastError=true)]
  static extern bool Read(uint action,uint param,out uint value,uint flags);
  [DllImport("user32.dll",EntryPoint="SystemParametersInfoW",SetLastError=true)]
  static extern bool Write(uint action,uint param,IntPtr value,uint flags);
  public static bool Get() { uint value; if(!Read(0x1042,0,out value,0)) throw new Win32Exception(); return value!=0; }
  public static void Set(bool value) {
    if(!Write(0x1043,0,new IntPtr(value?1:0),2)) throw new Win32Exception();
    if(Get()!=value) throw new InvalidOperationException("Animation readback mismatch");
  }
}
"@
    $original = [ElishAnimation]::Get()
    Mark 'BASELINE' $original
    if (-not $original) {
        Mark 'SKIPPED' 'already_disabled'
    } else {
        Start-Sleep -Seconds 22
        try {
            [ElishAnimation]::Set($false)
            Mark 'ANIMATION_OFF' ([ElishAnimation]::Get())
            Start-Sleep -Seconds 22
        } finally {
            [ElishAnimation]::Set($original)
            Mark 'RESTORED' ([ElishAnimation]::Get())
        }
        Start-Sleep -Seconds 5
    }
} catch {
    Mark 'ERROR' $_.Exception.Message
} finally {
    [IO.File]::WriteAllText('__BASE__.done','DONE')
}
'@.Replace('__BASE__',$base)
$enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
$vbs = 'Set sh = CreateObject("WScript.Shell")' + "`r`n" +
    ('WScript.Quit sh.Run("powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand {0}", 0, True)' -f $enc)
[IO.File]::WriteAllText("$base.vbs",$vbs,[Text.Encoding]::ASCII)
$registered = $false
$recording = $false
try {
    $action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument "//B //NoLogo $base.vbs"
    $principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    & $wpr -start CPU -start DesktopComposition
    if ($LASTEXITCODE -ne 0) { throw 'Could not start WPR' }
    $recording = $true
    Start-ScheduledTask -TaskName $tag
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $attempted = @{}
    while ($timer.Elapsed.TotalSeconds -lt 68 -and -not (Test-Path -LiteralPath "$base.done")) {
        if ($driveFocus -and (Test-Path -LiteralPath "$base.log")) {
            $markers = Get-Content -LiteralPath "$base.log" -Raw -Encoding UTF8
            $phase = if ($markers -match ' ANIMATION_OFF=False') { 'off' } elseif ($markers -match ' BASELINE=True') { 'baseline' }
            if ($phase -and -not $attempted.ContainsKey($phase) -and $markers -notmatch ' RESTORED=') {
                $attempted[$phase] = $true
                try { "FOCUS_$($phase.ToUpper()) " + ((& $driveFocus) -join ' ') }
                catch { "FOCUS_$($phase.ToUpper()) ERROR=$($_.Exception.Message)" }
            }
        }
        Start-Sleep -Milliseconds 350
    }
} finally {
    if ($recording) {
        & $wpr -stop $etl 'Explorer delay: baseline, client-area animations off, restoration'
        if ($LASTEXITCODE -ne 0) { Write-Warning 'WPR stop failed; do not blindly cancel' }
    }
    if (Test-Path -LiteralPath "$base.log") { Get-Content -LiteralPath "$base.log" -Encoding UTF8 }
    if (Test-Path -LiteralPath "$base.done") {
        if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
        Remove-Item -LiteralPath "$base.vbs","$base.log","$base.done"
    } else {
        Write-Warning "No completion marker; keep $tag so its finally can restore"
    }
}
if (-not (Test-Path -LiteralPath $etl -PathType Leaf)) { throw 'No trace artifact' }
"TRACE_SHA256=$((Get-FileHash -LiteralPath $etl).Hash)"
