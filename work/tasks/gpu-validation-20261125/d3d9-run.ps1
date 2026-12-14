param([switch]$Wrapped,[switch]$PresentOnly)
$ErrorActionPreference = 'Stop'
$out = Join-Path $PSScriptRoot $(if ($PresentOnly) { 'dgvoodoo-present' } elseif ($Wrapped) { 'dgvoodoo-control' } else { 'd3d9on12-r2' })
New-Item -ItemType Directory -Path $out | Out-Null
$result = 'ERROR'
function Note($text) { "$(Get-Date -Format o) $text" | Add-Content -LiteralPath "$out\run.log" }
function Capture($path) {
    $bounds = [Windows.Forms.Screen]::PrimaryScreen.Bounds
    $b = [Drawing.Bitmap]::new($bounds.Width,$bounds.Height)
    try {
        $g = [Drawing.Graphics]::FromImage($b)
        try { $g.CopyFromScreen($bounds.Location,[Drawing.Point]::Empty,$bounds.Size) } finally { $g.Dispose() }
        $b.Save($path,[Drawing.Imaging.ImageFormat]::Png)
    } finally { $b.Dispose() }
}
$first = Get-Date
try {
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'Not an interactive console session' }
    $exe = Join-Path $PSScriptRoot $(if ($PresentOnly) { 'dgvoodoo-stage\d3d9wrapped-present-x86.exe' } elseif ($Wrapped) { 'dgvoodoo-stage\d3d9wrapped-x86.exe' } else { 'd3d9on12-x86.exe' })
    $expected = if ($PresentOnly) { '08BFFC93E3AD263B0095D516C8A731F13D30EE3BD93C6B993D66FAB568CE8DCF' } elseif ($Wrapped) { 'F08905C7469D934D2D314A506A6ACACF51452CE3A88BE12DFB38857DEC924702' } else { '433092581108BAF18B68B1C56F7E42F4044CA14A452504117663B6C43273C649' }
    $hash = (Get-FileHash -LiteralPath $exe).Hash
    Note "EXE_SHA256=$hash"
    if ($hash -ne $expected) { throw 'Hash mismatch' }
    Add-Type -AssemblyName System.Windows.Forms,System.Drawing
    Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class TestDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
'@
    [TestDpi]::SetProcessDPIAware() | Out-Null
    $counter = 'Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory'
    $class = Get-CimClass -ClassName $counter -ErrorAction SilentlyContinue
    if ($class) { Note ("COUNTER_FIELDS=" + ($class.CimClassProperties.Name -join ',')) }
    else { Note 'GPU process memory counter class unavailable' }
    $modes = if ($Wrapped -or $PresentOnly) { 'windowed' } else { 'windowed','exclusive' }
    foreach ($mode in $modes) {
        $log = "$out\$mode.stdout"
        $p = Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -ArgumentList ('"{0}"' -f $mode) -WindowStyle Normal -PassThru `
            -RedirectStandardOutput $log -RedirectStandardError "$out\$mode.stderr"
        [void]$p.Handle
        Note "START $mode PID=$($p.Id)"
        $deadline = (Get-Date).AddSeconds(48)
        $sample = 0
        $frames = @{}
        while (-not $p.HasExited -and (Get-Date) -lt $deadline) {
            Start-Sleep -Milliseconds 550
            $lines = @(Get-Content -LiteralPath $log -Tail 55 -ErrorAction SilentlyContinue)
            $phase = @($lines -like 'MEM_PHASE=*') | Select-Object -Last 1
            if (-not $phase) { $phase = 'MEM_PHASE=startup' }
            $color = @($lines -like 'FRAME_COLOR=*') | Select-Object -Last 1
            if ($class) {
                $rows = @(Get-CimInstance -ClassName $counter -Filter ("Name LIKE 'pid_{0}[_]%'" -f $p.Id) -ErrorAction SilentlyContinue)
                if (-not $rows) {
                    # WQL implementations vary in whether bracket escaping is supported.
                    $rows = @(Get-CimInstance -ClassName $counter -ErrorAction SilentlyContinue |
                        Where-Object Name -Like "pid_$($p.Id)_*")
                }
                $t = Get-Date -Format o
                foreach ($row in $rows) {
                    [pscustomobject]@{Time=$t; PID=$p.Id; Phase=$phase; Frame=$color; Instance=$row.Name;
                        Dedicated=$row.DedicatedUsage; Shared=$row.SharedUsage; TotalCommitted=$row.TotalCommitted;
                        Local=$row.LocalUsage; NonLocal=$row.NonLocalUsage} |
                        Export-Csv -NoTypeInformation -Append -LiteralPath "$out\$mode-memory.csv"
                }
            }
            if ($color -and -not $frames.ContainsKey($color)) {
                $frames[$color] = $true
                $sample++
                try { Capture "$out\$mode-$sample.png" } catch { Note "CAPTURE_ERROR $mode $_" }
            }
        }
        if (-not $p.HasExited) { Stop-Process -Id $p.Id; $p.WaitForExit(); Note "TIMEOUT $mode" }
        else { Note ("EXIT {0} PID={1} CODE=0x{2:X8}" -f $mode,$p.Id,$p.ExitCode) }
    }
    $result = 'COMPLETE'
} catch { Note ($_ | Out-String) }
finally {
    $lo = $first.AddSeconds(-5).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $hi = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $query = "*[System[TimeCreated[@SystemTime >= '$lo' and @SystemTime <= '$hi']]]"
    foreach ($ch in 'Application','System') {
        wevtutil.exe epl $ch "$out\$ch.evtx" "/q:$query"
        Note "EVENTS_${ch}_EXIT=$LASTEXITCODE UTC=$lo..$hi"
    }
    $result | Set-Content -LiteralPath "$out\result.done"
}
