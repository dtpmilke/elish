# Runtime probe; break request is a separate explicit switch, under sender queue.
[CmdletBinding(PositionalBinding=$false)]
param([Parameter(Mandatory=$true)][string]$KdDir,
      [Parameter(Mandatory=$true)][string]$Library,
      [ValidateRange(0,90)][int]$BreakTimeoutSeconds=0,
      [long]$ExpectedBootId=0, [long]$ExpectedWrapperPid=0, [long]$ExpectedWrapperStartTicks=0,
      [long]$ExpectedKdPid=0, [long]$ExpectedKdStartTicks=0, [string]$ExpectedKernelBase='')
$ErrorActionPreference = 'Stop'
. $Library
$ticketDir = Join-Path $KdDir 'requests\tickets'
$tickets = @()
if (Test-Path -LiteralPath $ticketDir) { $tickets = @(Get-ChildItem -LiteralPath $ticketDir -Filter '*.ticket') }
if ($BreakTimeoutSeconds -gt 0) {
    if ($tickets.Count -gt 0) { throw 'foreign queued/inflight request; break refused' }
    $q = Enter-KdSendQueue -Root $KdDir -WaitSeconds 0
    if (-not $q.Ok) { throw 'sender queue admission failed; break refused' }
    try {
        foreach ($name in @('in.txt', 'break', 'blocked-request.json')) {
            if (Test-Path -LiteralPath (Join-Path $KdDir $name)) { throw 'pending request; break refused' }
        }
        $before = Get-KdStatus -Root $KdDir
        if ($ExpectedBootId -le 0 -or $ExpectedWrapperPid -le 0 -or $ExpectedWrapperStartTicks -le 0 -or
            $ExpectedKdPid -le 0 -or $ExpectedKdStartTicks -le 0 -or -not $ExpectedKernelBase -or
            $before.Verdict -ne 'ok' -or -not $before.Alive -or -not $before.KdAlive -or
            $before.BootId -ne $ExpectedBootId -or $before.WrapperPid -ne $ExpectedWrapperPid -or
            $before.Raw.WrapperStartTicks -ne $ExpectedWrapperStartTicks -or $before.KdPid -ne $ExpectedKdPid -or
            (Get-KdProcStartTicks $ExpectedKdPid) -ne $ExpectedKdStartTicks -or
            $before.Raw.KernelBase -cne $ExpectedKernelBase) { throw 'identity changed at queue admission; break refused' }
        $r = Invoke-KdBreakRequest -KdDir $KdDir -TimeoutSeconds $BreakTimeoutSeconds
        $r | ConvertTo-Json -Depth 12 -Compress
        exit ([int]$r.ExitCode)
    } finally { Exit-KdSendQueue $q }
}
$s = Get-KdStatus -Root $KdDir
$kp = $null
if ($s.KdPid -gt 0) { $kp = Get-Process -Id $s.KdPid -ErrorAction Stop }
$modules = @()
if ($kp) {
    foreach ($m in $kp.Modules) {
        if ($m.ModuleName -ieq 'dbgeng.dll' -or $m.ModuleName -ieq 'hfi_bridge.dll') {
            $modules += @{ Name=$m.ModuleName; Path=$m.FileName;
                Sha256=(Get-FileHash -LiteralPath $m.FileName -Algorithm SHA256).Hash.ToLowerInvariant();
                Version=$m.FileVersionInfo.FileVersion }
        }
    }
}
$os = Get-CimInstance Win32_OperatingSystem
@{ Status=$s; KdStartTicks= $(if ($kp) { $kp.StartTime.ToUniversalTime().Ticks } else { 0 });
   Modules=@($modules); HostBootTicks=$os.LastBootUpTime.ToUniversalTime().Ticks;
   Pending=(($tickets.Count -gt 0) -or (Test-Path -LiteralPath (Join-Path $KdDir 'in.txt')) -or
            (Test-Path -LiteralPath (Join-Path $KdDir 'break')) -or
            (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json')));
   LogPos=(Get-KdLogPos -Root $KdDir) } | ConvertTo-Json -Depth 12 -Compress
