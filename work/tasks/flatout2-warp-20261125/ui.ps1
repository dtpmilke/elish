param([string]$Run,[string]$Step,[string]$Action,[string]$Keys)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot $Run
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$prefix = Join-Path $dir $Step
$log = "$prefix.log"
function Note($text) { "$(Get-Date -Format o) $text" | Add-Content -LiteralPath $log }
try {
    Add-Type -ReferencedAssemblies System.Drawing,System.Windows.Forms -TypeDefinition @'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Windows.Forms;
using System.Runtime.InteropServices;
public static class RaceUI {
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public Payload data; }
    [StructLayout(LayoutKind.Explicit)] struct Payload {
        [FieldOffset(0)] public Keyboard key;
        [FieldOffset(0)] public Mouse mouse;
    }
    [StructLayout(LayoutKind.Sequential)] struct Keyboard {
        public ushort vk, scan; public uint flags, time; public IntPtr extra;
    }
    [StructLayout(LayoutKind.Sequential)] struct Mouse {
        public int x,y; public uint data,flags,time; public IntPtr extra;
    }
    [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count, INPUT[] items, int size);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr window,int command);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint pid);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    public static uint ForegroundPid() { uint pid; GetWindowThreadProcessId(GetForegroundWindow(),out pid); return pid; }
    static void Scan(ushort code,uint flags) {
        var i = new INPUT{type=1}; i.data.key.scan=code; i.data.key.flags=8|flags;
        if (SendInput(1,new INPUT[]{i},Marshal.SizeOf(typeof(INPUT)))!=1)
            throw new InvalidOperationException("SendInput failed: "+Marshal.GetLastWin32Error());
    }
    public static void Key(ushort code,bool extended,int duration) {
        uint flags=extended?1u:0u;
        Scan(code,flags);
        try { System.Threading.Thread.Sleep(duration); } finally { Scan(code,flags|2); }
    }
    public static void Click(int px,int py,uint owner) {
        Rectangle b=Screen.PrimaryScreen.Bounds;
        var p=new Point(b.Left+b.Width*px/100,b.Top+b.Height*py/100);
        uint pid; GetWindowThreadProcessId(WindowFromPoint(p),out pid);
        if(pid!=owner || !SetCursorPos(p.X,p.Y)) throw new InvalidOperationException("Click not on game window");
        var events=new INPUT[2];
        events[0].data.mouse.flags=2;
        events[1].data.mouse.flags=4;
        if(SendInput(2,events,Marshal.SizeOf(typeof(INPUT)))!=2) throw new InvalidOperationException("Click failed");
    }
    public static void Snap(string path) {
        Rectangle b=Screen.PrimaryScreen.Bounds;
        using(var bmp=new Bitmap(b.Width,b.Height))
        using(var g=Graphics.FromImage(bmp)) {
            g.CopyFromScreen(b.Location,Point.Empty,b.Size);
            bmp.Save(path,ImageFormat.Png);
        }
    }
}
'@
    [RaceUI]::SetProcessDPIAware() | Out-Null
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'Not interactive' }
    $game = 'C:\Games\FlatOut 2'
    $pidFile = Join-Path $dir 'game.pid'
    function CurrentGame {
        if (-not (Test-Path -LiteralPath $pidFile)) { return }
        $n = [int](Get-Content -LiteralPath $pidFile)
        Get-Process -Id $n -ErrorAction SilentlyContinue | Where-Object ProcessName -eq 'FlatOut2'
    }
    function State($proc) {
        if (-not $proc) { Note 'PROCESS_ABSENT'; return }
        $proc.Refresh()
        if ($proc.HasExited) { Note ('EXIT PID={0} CODE=0x{1:X8}' -f $proc.Id,$proc.ExitCode); return }
        Note "PID=$($proc.Id) Session=$($proc.SessionId) Responding=$($proc.Responding) CPU=$($proc.CPU) Foreground=$([RaceUI]::ForegroundPid()) Minimized=$([RaceUI]::IsIconic($proc.MainWindowHandle)) Title=$($proc.MainWindowTitle)"
        if ($Run -eq 'baseline' -and $Step -match '^m[0-9]') {
            $n = $proc.Id
            $rows = @(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory -ErrorAction SilentlyContinue |
                Where-Object Name -Like "pid_${n}_*")
            foreach ($r in $rows) {
                Note "GPU_MEMORY PID=$n INSTANCE=$($r.Name) SHARED=$($r.SharedUsage) DEDICATED=$($r.DedicatedUsage) COMMITTED=$($r.TotalCommitted)"
            }
            if (-not $rows) { Note "GPU_MEMORY PID=$n no instance" }
        }
    }
    function Snap($tag) {
        [RaceUI]::Snap("$prefix-$tag.png")
    }
    function FocusGame($proc) {
        if (-not $proc -or $proc.HasExited) { throw 'Game exited' }
        $proc.Refresh()
        if ([RaceUI]::ForegroundPid() -ne $proc.Id) {
            if ([RaceUI]::IsIconic($proc.MainWindowHandle)) {
                [RaceUI]::ShowWindowAsync($proc.MainWindowHandle,9) | Out-Null
                Start-Sleep -Milliseconds 250
            }
            [RaceUI]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
            Start-Sleep -Milliseconds 250
        }
        if ([RaceUI]::ForegroundPid() -ne $proc.Id) { throw 'Game does not own foreground' }
    }
    function Send($proc,$name) {
        FocusGame $proc
        if ($name -match '^Click([1-9][0-9]?)x([1-9][0-9]?)$') {
            Note "INPUT=$name"
            [RaceUI]::Click([int]$Matches[1],[int]$Matches[2],$proc.Id)
            return
        }
        $scan = @{ Enter=0x1C; Space=0x39; Up=0x48; Down=0x50; Left=0x4B; Right=0x4D; Gas=0x48; Esc=0x01; Back=0x0E; F=0x21; O=0x18; Two=0x03; Home=0x47; End=0x4F }
        if (-not $scan.ContainsKey($name)) { throw "Unknown key $name" }
        Note "INPUT=$name"
        [RaceUI]::Key($scan[$name],($name -in 'Up','Down','Left','Right','Gas','Home','End'),$(if ($name -eq 'Gas') { 2200 } else { 120 }))
    }
    $p = CurrentGame
    switch ($Action) {
        start {
            if (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue) { throw 'Game already running' }
            $p = Start-Process -FilePath "$game\FlatOut2.exe" -WorkingDirectory $game -PassThru
            $p.Id | Set-Content -LiteralPath $pidFile
            Start-Sleep -Seconds 7
            State $p
            Snap 'initial'
            $filterStart = (Get-Date).AddSeconds(-20)
        }
        key {
            $n = 0
            foreach ($key in $Keys.Split(',')) {
                Send $p $key
                Start-Sleep -Milliseconds 1300
                Snap ('key{0:d2}' -f (++$n))
                State $p
                if ($p.HasExited) { break }
            }
            $filterStart = (Get-Date).AddSeconds(-25)
        }
        snap { State $p; Snap 'now' }
        focus {
            State $p
            Snap 'before'
            FocusGame $p
            Start-Sleep -Milliseconds 800
            State $p
            Snap 'after'
        }
        { $_ -in 'race','watch','dump' } {
            $filterStart = Get-Date
            Snap 'before'
            if ($Action -eq 'race') { Send $p 'Enter' } else {
                $prior = Get-ChildItem -LiteralPath $dir -Filter '*.log' -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
                if ($prior) { $filterStart = $prior.LastWriteTime }
            }
            $timer = [Diagnostics.Stopwatch]::StartNew()
            $samples = if ($Action -eq 'dump' -or ($Action -eq 'watch' -and (-not $p -or -not $p.Responding))) { @(0) } else { @(1,3,5,10,20,30,45) }
            foreach ($second in $samples) {
                if (-not $p) { State $p; break }
                while ($timer.Elapsed.TotalSeconds -lt $second -and -not $p.HasExited) { Start-Sleep -Milliseconds 200 }
                State $p
                Snap ('t{0:d2}' -f $second)
                if ($p.HasExited) { break }
                if ($second -eq 30 -and $p.Responding -and [RaceUI]::ForegroundPid() -eq $p.Id) {
                    Send $p 'Gas'
                    Snap 'after-gas'
                }
            }
            if ($p -and -not $p.HasExited) {
                try {
                    $p.Modules | Where-Object ModuleName -Match '(?i)d3d|warp|qcdx|dxgi' |
                        ForEach-Object { Note "MODULE=$($_.FileName)" }
                } catch { Note "MODULE_ENUM_FAILED=$($_.Exception.Message)" }
            }
            if ($p -and -not $p.HasExited -and ($Action -eq 'dump' -or -not $p.Responding)) {
                $timer.Restart()
                $captures = @()
                foreach ($minuteMark in 0,10) {
                    while ($timer.Elapsed.TotalSeconds -lt $minuteMark -and -not $p.HasExited) { Start-Sleep -Milliseconds 100 }
                    if ($p.HasExited) { State $p; break }
                    $dump = "$prefix-hang-$minuteMark.dmp"
                    Note "DUMP_START PID=$($p.Id) PATH=$dump"
                    $d = Start-Process -FilePath "$env:windir\System32\rundll32.exe" -ArgumentList "C:\Windows\System32\comsvcs.dll, MiniDump $($p.Id) $dump full" -PassThru -WindowStyle Hidden
                    $captures += @{Process=$d; Path=$dump}
                }
                foreach ($item in $captures) {
                    $item.Process | Wait-Process -Timeout 12 -ErrorAction SilentlyContinue
                    if (Test-Path -LiteralPath $item.Path) { Note "DUMP_BYTES=$((Get-Item -LiteralPath $item.Path).Length) PATH=$($item.Path)" }
                }
                Snap 'after-dumps'
            }
        }
        stop {
            if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id; $p.WaitForExit(5000) | Out-Null }
        }
        default { throw "Unknown action: $Action" }
    }
    if ($filterStart -and (($p -and $p.HasExited) -or $Action -in 'race','watch','dump')) {
        $lo = $filterStart.AddSeconds(-10).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
        $hi = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
        $query = "*[System[TimeCreated[@SystemTime >= '$lo' and @SystemTime <= '$hi']]]"
        foreach ($channel in 'Application','System') {
            & wevtutil.exe epl $channel "$prefix-$channel.evtx" "/q:$query"
            Note "EVENT_EXPORT $channel EXIT=$LASTEXITCODE UTC=$lo..$hi"
        }
    }
    'OK' | Set-Content -LiteralPath "$prefix.done"
} catch {
    Note ($_ | Out-String)
    'ERROR' | Set-Content -LiteralPath "$prefix.done"
    throw
}
