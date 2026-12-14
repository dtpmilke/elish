param([ValidateSet('arm64','x86')][string]$Arch,[switch]$Visible)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$tag = if ($Visible) { "$Arch-visible" } else { $Arch }
$out = Join-Path $PSScriptRoot $tag
New-Item -ItemType Directory -Path $out | Out-Null
$start = Get-Date
function Log($text) { "$(Get-Date -Format o) $text" | Add-Content -LiteralPath "$out\bench.log" }
function Screen($path) {
    $r = [Windows.Forms.Screen]::PrimaryScreen.Bounds
    $b = [Drawing.Bitmap]::new($r.Width,$r.Height)
    try {
        $g = [Drawing.Graphics]::FromImage($b)
        try { $g.CopyFromScreen($r.Location,[Drawing.Point]::Empty,$r.Size) } finally { $g.Dispose() }
        $b.Save($path,[Drawing.Imaging.ImageFormat]::Png)
    } finally { $b.Dispose() }
}
$rc = 'ERROR'
try {
    $session = (Get-Process -Id $PID).SessionId
    if (-not $session) { throw 'Not in the physical user session' }
    Log "SESSION=$session ARCH=$Arch"
    Add-Type -AssemblyName System.Windows.Forms,System.Drawing
    Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class BenchDPI {
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
'@
    [BenchDPI]::SetProcessDPIAware() | Out-Null
    $kinds = if ($Visible) { 'present' } else { 'draw','present' }
    foreach ($kind in $kinds) {
        $exe = Join-Path $PSScriptRoot "d3d11-$kind-$Arch.exe"
        Log "START $kind SHA256=$((Get-FileHash -LiteralPath $exe).Hash)"
        $style = if ($Visible) { 'Normal' } else { 'Hidden' }
        $p = Start-Process -WorkingDirectory $out -FilePath $exe -WindowStyle $style -PassThru `
            -RedirectStandardOutput "$out\$kind.log" -RedirectStandardError "$out\$kind.err"
        if ($kind -eq 'present') {
            foreach ($n in 1..5) {
                Start-Sleep -Milliseconds 1700
                if (-not $p.HasExited) {
                    try { Screen "$out\present-$n.png" } catch { Log "SCREEN_ERROR=$_"}
                }
            }
        }
        [void]$p.Handle
        if (-not $p.WaitForExit(48000)) {
            Stop-Process -Id $p.Id -Force
            Log "TIMEOUT $kind"
        } else { Log ("END {0} PID={1} EXIT=0x{2:X8}" -f $kind,$p.Id,$p.ExitCode) }
    }
    if ($Arch -eq 'arm64' -and -not $Visible) {
        $dx = Start-Process "$env:windir\System32\dxdiag.exe" -ArgumentList "/whql:off /x $out\dxdiag.xml" -PassThru -WindowStyle Hidden
        if (-not $dx.WaitForExit(35000)) {
            Stop-Process -Id $dx.Id -Force
            Log 'DXDIAG_TIMEOUT'
        } else { Log "DXDIAG_EXIT=$($dx.ExitCode)" }
    }
    $rc = 'COMPLETE'
} catch {
    Log ($_ | Out-String)
} finally {
    $lo = $start.AddSeconds(-5).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $hi = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $query = "*[System[TimeCreated[@SystemTime >= '$lo' and @SystemTime <= '$hi']]]"
    foreach ($ch in 'Application','System') {
        wevtutil.exe epl $ch "$out\$ch.evtx" "/q:$query"
        Log "EVENTS_${ch}_EXIT=$LASTEXITCODE UTC=$lo..$hi"
    }
    $rc | Set-Content -LiteralPath "$out\result.done"
}
