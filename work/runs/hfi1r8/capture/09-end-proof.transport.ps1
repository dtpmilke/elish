
param([string]$Config)
$ErrorActionPreference='Stop'
$c=Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
. $c.library
$q=Enter-KdSendQueue -Root $c.kd_dir -WaitSeconds 0
if (-not $q.Ok) { throw 'capture queue admission refused' }
try {
 $s=Get-KdStatus -Root $c.kd_dir
 if ($s.Verdict -ne 'ok' -or -not $s.Alive -or -not $s.KdAlive -or
     $s.EffectiveState -ne 'break' -or $s.BootId -ne $c.boot_id -or
     $s.WrapperPid -ne $c.wrapper_pid -or $s.KdPid -ne $c.kd_pid -or
     $s.Raw.WrapperStartTicks -ne $c.wrapper_start_ticks -or
     (Get-KdProcStartTicks $c.kd_pid) -ne $c.kd_start_ticks -or
     $s.Raw.KernelBase -cne $c.kernel_base -or
     $s.Raw.BreakSinceUtc -cne $c.break_since -or
     (Get-KdLogPos $c.kd_dir) -cne $c.cursor) { throw 'capture identity/stop/cursor changed at queue admission' }
 foreach ($n in @('in.txt','break','blocked-request.json')) {
  if (Test-Path -LiteralPath (Join-Path $c.kd_dir $n)) { throw 'pending request at capture admission' }
 }
 $lines=[IO.File]::ReadAllLines($c.command_file)
 if ($lines.Count -ne 1 -or $lines[0] -cne $c.command) { throw 'command file changed' }
 # Equivalent to Stay / NoNormalize: validate without normalization, then the
 # one-request primitive while retaining the queue through the final receipt.
 $v=Test-KdCommandLine -Line $lines[0] -AllowDanger:([bool]$c.allow_blob)
 if (-not $v.Ok -or $v.Command -cne $lines[0]) { throw 'capture command rejected' }
 $r=Send-KdOne -Root $c.kd_dir -Kind ordinary -Command $lines[0] -TimeoutSeconds 3
 $r.Mode='Stay'
 $r | ConvertTo-Json -Depth 12 -Compress
 exit ([int]$r.ExitCode)
} finally { Exit-KdSendQueue $q }
