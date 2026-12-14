# kdbreak.ps1 v3: one break-in ATTEMPT (Ctrl event into the kd console). Called by kdwrap, which checks the result in the log.
# Methods (kdwrap rotates them per attempt):
#   ctrl-break-grp0  : CTRL_BREAK_EVENT to console group 0 (what v2 did: worked on the real kd at times)
#   ctrl-c-grp0      : CTRL_C_EVENT to group 0
#   ctrl-break-pid   : CTRL_BREAK_EVENT to process group = kd pid (only works if kd is a group leader)
# NOT verified against a real kd offline (see REPORT.md, section "Not verified offline").
# ASCII-only file.
param(
    [int]$TargetPid = 0,
    [string]$KdDir = '',
    [string]$Method = 'ctrl-break-grp0',
    [string]$ResultFile = ''
)
if (-not $KdDir) { $KdDir = $env:ELISH_KD_ROOT }
if (-not $KdDir) { $KdDir = 'C:\kd' }
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class KdBrk {
  [DllImport("kernel32.dll")] public static extern bool FreeConsole();
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool AttachConsole(uint p);
  [DllImport("kernel32.dll")] public static extern bool SetConsoleCtrlHandler(IntPtr h, bool add);
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool GenerateConsoleCtrlEvent(uint e, uint g);
}
"@
$logFile = Join-Path $KdDir 'kdbreak.log'
function Log([string]$m) { try { [IO.File]::AppendAllText($logFile, ((Get-Date -Format s) + ' ' + $m + "`r`n")) } catch {} }
if ($TargetPid -le 0) { Log 'no target pid'; exit 1 }
$free = [KdBrk]::FreeConsole()
$att = [KdBrk]::AttachConsole([uint32]$TargetPid)
$attErr = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
$sent = $false; $sendErr = 0
if ($att) {
    [KdBrk]::SetConsoleCtrlHandler([IntPtr]::Zero, $true) | Out-Null   # ignore the event in this helper itself
    switch ($Method) {
        'ctrl-c-grp0'     { $sent = [KdBrk]::GenerateConsoleCtrlEvent(0, 0) }
        'ctrl-break-pid'  { $sent = [KdBrk]::GenerateConsoleCtrlEvent(1, [uint32]$TargetPid) }
        default           { $sent = [KdBrk]::GenerateConsoleCtrlEvent(1, 0) }
    }
    $sendErr = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
    Start-Sleep -Milliseconds 400
}
[KdBrk]::FreeConsole() | Out-Null
$json = (@{ TargetPid = $TargetPid; Method = $Method; FreeConsole = $free; AttachOk = $att; AttachWin32Error = $attErr; SendOk = $sent; SendWin32Error = $sendErr; TimeUtc = [DateTime]::UtcNow.ToString('o') } | ConvertTo-Json -Compress)
Log $json
if ($ResultFile) { [IO.File]::WriteAllText($ResultFile, $json) }
if ($att -and $sent) { exit 0 } else { exit 1 }
