# QA check 7: unit tests - synthetic out.log fixtures, pure state classifier,
# all 8 states, ordering edges, freshness/stale, in.txt, ARP remap, missing tools.
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'UNIT-TESTS'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
$fixtures = Join-Path $PSScriptRoot 'fixtures'
$tmp = Join-Path $OutDir 'unit'
Ensure-Dir $tmp
$script:pass = 0
$script:fail = 0

function Next-FindingId { return ('F' + ([string]($r.Findings.Count + 1))) }

function Assert-Case {
    param([string]$Name, [bool]$Cond, [string]$Detail = '')
    if ($Cond) {
        $script:pass++
        Add-Evidence $r ('PASS ' + $Name + $(if ($Detail) { ' | ' + $Detail } else { '' }))
    } else {
        $script:fail++
        Add-Finding $r (Next-FindingId) ('unit:' + $Name) 'assertion failed' $Detail 'make implementation satisfy the state/ordering contract'
    }
}

function New-Evidence {
    param(
        [string]$AdbState = 'absent', [string]$AdbSerial = 'ELISH_SERIAL',
        [string]$FastbootState = 'absent',
        [bool]$Ssh = $false, [bool]$Ping = $false, [bool]$Tcp22 = $false, [bool]$ArpMatch = $false,
        [bool]$KdProcess = $false, [bool]$OutlogExists = $false, [double]$OutlogAge = -1,
        [string]$LastEvent = 'unknown', [string]$BugcheckCode = ''
    )
    return @{
        adb      = @{ state = $AdbState; serial = $AdbSerial }
        fastboot = @{ state = $FastbootState }
        windows  = @{ ssh = $Ssh; ping = $Ping; tcp22 = $Tcp22; arp_match = $ArpMatch }
        kd       = @{
            process = $KdProcess; outlog_exists = $OutlogExists; outlog_age_s = $OutlogAge
            last_event = $LastEvent; bugcheck_code = $BugcheckCode
        }
    }
}

function Get-StateOf {
    param($Ev, [int]$Fresh = 900)
    return (Get-DevStatusState -Evidence $Ev -KdFreshSeconds $Fresh)
}

function New-FixtureDir {
    param([string]$Name, [string]$Fixture, [int]$AgeSeconds = 0)
    $dir = Join-Path $tmp $Name
    if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue }
    Ensure-Dir $dir
    $src = Join-Path $fixtures ($Fixture + '\out.log')
    $dst = Join-Path $dir 'out.log'
    Copy-Item -LiteralPath $src -Destination $dst -Force
    $item = Get-Item -LiteralPath $dst
    $item.LastWriteTime = (Get-Date).AddSeconds(-1 * $AgeSeconds)
    return $dir
}

function Get-ParsedLog {
    param([string]$FixtureName)
    $log = Read-KdOutLog -Path (Join-Path $fixtures ($FixtureName + '\out.log'))
    $ev = Get-KdLastEvent -Lines $log.tail_lines
    return [pscustomobject]@{ Log = $log; Event = $ev }
}

# ---------- 0. dot-source and function presence ----------
Add-Evidence $r ('dot-sourcing: ' + $scriptPath)
try {
    . $scriptPath
    Add-Evidence $r 'dot-source: OK (main body skipped)'
} catch {
    Add-Finding $r (Next-FindingId) 'dot-source' ('dot-sourcing devstatus.ps1 failed: ' + $_.Exception.Message) $_.Exception.Message 'guard main body with $MyInvocation.InvocationName -ne "." so functions are dot-sourceable'
}
foreach ($fn in @('Get-DevStatusState', 'Get-KdLastEvent', 'Read-KdOutLog', 'Get-WindowsEvidence', 'Invoke-DevStatusReport', 'Invoke-ReadonlyCommand', 'ConvertTo-AsciiText')) {
    $exists = [bool](Get-Command -Name $fn -CommandType Function -ErrorAction SilentlyContinue)
    Assert-Case ('function present: ' + $fn) $exists ('Get-Command=' + $exists)
}

# ---------- 1. pure state classifier: all 8 states ----------
$v = Get-StateOf (New-Evidence -AdbState 'device')
Assert-Case 'state ANDROID (adb device)' ($v.state -eq 'ANDROID') ('state=' + $v.state + '; reason=' + $v.reason)
$v = Get-StateOf (New-Evidence -AdbState 'unauthorized')
Assert-Case 'state ANDROID (adb unauthorized)' ($v.state -eq 'ANDROID') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -AdbState 'device' -Ssh $true)
Assert-Case 'ordering ANDROID beats ssh/WINDOWS_UP' ($v.state -eq 'ANDROID') ('state=' + $v.state)

$v = Get-StateOf (New-Evidence -FastbootState 'present')
Assert-Case 'state FASTBOOT' ($v.state -eq 'FASTBOOT') ('state=' + $v.state + '; reason=' + $v.reason)
$v = Get-StateOf (New-Evidence -FastbootState 'present' -Ssh $true)
Assert-Case 'ordering FASTBOOT beats ssh/WINDOWS_UP' ($v.state -eq 'FASTBOOT') ('state=' + $v.state)

$v = Get-StateOf (New-Evidence -Ssh $true)
Assert-Case 'state WINDOWS_UP' ($v.state -eq 'WINDOWS_UP') ('state=' + $v.state + '; reason=' + $v.reason)

$v = Get-StateOf (New-Evidence -Ssh $true -KdProcess $true -OutlogExists $true -OutlogAge 30 -LastEvent 'running')
Assert-Case 'state WINDOWS_UP_UNDER_KD (ssh + kd running)' ($v.state -eq 'WINDOWS_UP_UNDER_KD') ('state=' + $v.state + '; reason=' + $v.reason)
$v = Get-StateOf (New-Evidence -KdProcess $true -OutlogExists $true -OutlogAge 30 -LastEvent 'connected')
Assert-Case 'state WINDOWS_UP_UNDER_KD (kd attached, ssh not confirmed)' ($v.state -eq 'WINDOWS_UP_UNDER_KD') ('state=' + $v.state)

$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 30 -LastEvent 'stopped')
Assert-Case 'state KD_STOPPED' ($v.state -eq 'KD_STOPPED') ('state=' + $v.state + '; reason=' + $v.reason)

$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 30 -LastEvent 'bugcheck' -BugcheckCode '124')
Assert-Case 'state KD_BUGCHECK' ($v.state -eq 'KD_BUGCHECK') ('state=' + $v.state + '; reason=' + $v.reason)
Assert-Case 'KD_BUGCHECK reason carries bugcheck code' ($v.reason -match '124') ('reason=' + $v.reason)
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 30 -LastEvent 'bugcheck')
Assert-Case 'state KD_BUGCHECK without code still KD_BUGCHECK' ($v.state -eq 'KD_BUGCHECK') ('state=' + $v.state)

$v = Get-StateOf (New-Evidence -Ping $true)
Assert-Case 'state REBOOTING_OR_UNKNOWN (ping only)' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state + '; reason=' + $v.reason)
$v = Get-StateOf (New-Evidence -Tcp22 $true)
Assert-Case 'state REBOOTING_OR_UNKNOWN (tcp22 only)' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 30 -LastEvent 'reconnect')
Assert-Case 'state REBOOTING_OR_UNKNOWN (fresh reconnect)' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 30 -LastEvent 'shutdown')
Assert-Case 'state REBOOTING_OR_UNKNOWN (fresh shutdown)' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -ArpMatch $true)
Assert-Case 'state REBOOTING_OR_UNKNOWN (stale arp match only)' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state)

$v = Get-StateOf (New-Evidence)
Assert-Case 'state ABSENT (no evidence)' ($v.state -eq 'ABSENT') ('state=' + $v.state + '; reason=' + $v.reason)
Assert-Case 'ABSENT reason non-empty' ([bool]($v.reason.Trim().Length -gt 0)) ('reason=' + $v.reason)

# ---------- 2. freshness / stale handling ----------
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 901 -LastEvent 'bugcheck' -BugcheckCode '124') -Fresh 900
Assert-Case 'stale bugcheck log does NOT yield KD_BUGCHECK' ($v.state -notin @('KD_BUGCHECK', 'KD_STOPPED', 'WINDOWS_UP_UNDER_KD')) ('state=' + $v.state + ' (age=901 > KdFreshSeconds=900)')
Assert-Case 'stale bugcheck log with no other evidence => ABSENT' ($v.state -eq 'ABSENT') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 900 -LastEvent 'bugcheck' -BugcheckCode '124') -Fresh 900
Assert-Case 'freshness boundary: age == KdFreshSeconds is fresh (KD_BUGCHECK)' ($v.state -eq 'KD_BUGCHECK') ('state=' + $v.state + ' age=900 limit=900')
$v = Get-StateOf (New-Evidence -Ssh $true -OutlogExists $true -OutlogAge 5000 -LastEvent 'bugcheck')
Assert-Case 'stale bugcheck log + ssh ok => WINDOWS_UP' ($v.state -eq 'WINDOWS_UP') ('state=' + $v.state)
$v = Get-StateOf (New-Evidence -OutlogExists $false -OutlogAge 30 -LastEvent 'bugcheck')
Assert-Case 'missing out.log never yields KD_*' ($v.state -eq 'ABSENT') ('state=' + $v.state)

# ---------- 3. log parser: markers and ordering ----------
$cases = @(
    @{ Fixture = 'kd_running'; ExpectedEvent = 'running'; Desc = 'last >>> g => running' },
    @{ Fixture = 'kd_stopped'; ExpectedEvent = 'stopped'; Desc = 'real break instruction, no resume => stopped' },
    @{ Fixture = 'kd_live_stopped'; ExpectedEvent = 'stopped'; Desc = 'live stopped tail (break exception + wrapper output, no g) => stopped' },
    @{ Fixture = 'kd_bugcheck'; ExpectedEvent = 'bugcheck'; Desc = 'bugcheck tail => bugcheck' },
    @{ Fixture = 'kd_bugcheck_reboot'; ExpectedEvent = 'reconnect'; Desc = 'bugcheck then .reboot/Shutdown/Waiting => reconnect (not bugcheck)' },
    @{ Fixture = 'kd_bugcheck_shutdown'; ExpectedEvent = 'shutdown'; Desc = 'bugcheck then Shutdown => shutdown (not bugcheck)' },
    @{ Fixture = 'kd_rebooting'; ExpectedEvent = 'reconnect'; Desc = 'reboot without bugcheck => reconnect' },
    @{ Fixture = 'kd_waiting'; ExpectedEvent = 'reconnect'; Desc = 'waiting to reconnect => reconnect' },
    @{ Fixture = 'kd_supersede_connected'; ExpectedEvent = 'connected'; Desc = 'fatal 0x101 then shutdown/reconnect/new connect => connected supersedes (not bugcheck)' },
    @{ Fixture = 'kd_fatal_only'; ExpectedEvent = 'bugcheck'; Desc = '*** Fatal System Error banner => bugcheck' }
)
$parsed = @{}
foreach ($c in $cases) {
    $p = Get-ParsedLog -FixtureName $c.Fixture
    $parsed[$c.Fixture] = $p
    Assert-Case ('parser ' + $c.Fixture + ': ' + $c.Desc) ($p.Event.last_event -eq $c.ExpectedEvent) ('last_event=' + $p.Event.last_event + ' expected=' + $c.ExpectedEvent + ' lines=' + $p.Log.tail_lines.Count)
    Assert-Case ('parser ' + $c.Fixture + ': tail_lines non-empty') ([bool]($p.Log.tail_lines.Count -gt 0)) ('tail_lines=' + $p.Log.tail_lines.Count)
}
Assert-Case 'parser kd_bugcheck: bugcheck_code captures 124' ([string]$parsed['kd_bugcheck'].Event.bugcheck_code -match '124') ('code=' + $parsed['kd_bugcheck'].Event.bugcheck_code)
$fatalCode = [string]$parsed['kd_fatal_only'].Event.bugcheck_code
Assert-Case 'parser kd_fatal_only: captures 0x101 bugcheck code' ($fatalCode -match '101') ('bugcheck_code=' + $fatalCode)
Assert-Case 'parser: empty input => unknown' ((Get-KdLastEvent -Lines @()).last_event -eq 'unknown') 'empty lines'
Assert-Case 'parser: bare debugger prompt alone => not stopped (post-exit flush artifact)' ((Get-KdLastEvent -Lines @('0: kd> ')).last_event -ne 'stopped') ('last_event=' + (Get-KdLastEvent -Lines @('0: kd> ')).last_event)
$pExit = Get-ParsedLog -FixtureName 'kd_exited_prompt'
Assert-Case 'parser kd_exited_prompt: kd exited + trailing prompt => NOT stopped' ($pExit.Event.last_event -ne 'stopped') ('last_event=' + $pExit.Event.last_event)
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 5 -LastEvent $pExit.Event.last_event)
Assert-Case 'classifier: post-exit artifact => NOT KD_STOPPED' ($v.state -ne 'KD_STOPPED') ('state=' + $v.state + ' last_event=' + $pExit.Event.last_event)
$pSuper = Get-ParsedLog -FixtureName 'kd_supersede_connected'
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 5 -LastEvent $pSuper.Event.last_event -BugcheckCode $pSuper.Event.bugcheck_code)
Assert-Case 'classifier: superseded bugcheck => NOT KD_BUGCHECK' ($v.state -ne 'KD_BUGCHECK') ('state=' + $v.state + ' last_event=' + $pSuper.Event.last_event)

# ---- real (read-only) log regression cases from C:\kd and C:\kd\log ----
function Read-LogRange {
    param([string]$Path, [int]$From, [int]$To)
    $all = @(Get-Content -LiteralPath $Path -ErrorAction Stop)
    if ($all.Count -eq 0) { return @() }
    if ($From -lt 1) { $From = 1 }
    $to2 = [Math]::Min($To, $all.Count)
    if ($to2 -lt $From) { return @() }
    return @($all[($From - 1)..($to2 - 1)])
}
try {
    $rExit = Read-LogRange -Path 'C:\kd\log\out-20261104-1328.log' -From 62 -To 73
    $evExit = Get-KdLastEvent -Lines $rExit
    Assert-Case 'REAL archive out-20261104-1328.log:62-73 (kd exited + kd>) => NOT stopped' ($evExit.last_event -ne 'stopped') ('last_event=' + $evExit.last_event + ' lines=' + $rExit.Count)
    $v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 5 -LastEvent $evExit.last_event)
    Assert-Case 'REAL archive post-exit tail => NOT KD_STOPPED' ($v.state -ne 'KD_STOPPED') ('state=' + $v.state)

    $rSuper = Read-LogRange -Path 'C:\kd\log\out-20261104-1108.log' -From 5765 -To 5920
    $evSuper = Get-KdLastEvent -Lines $rSuper
    Assert-Case 'REAL archive out-20261104-1108.log:5765-5920 supersession => NOT bugcheck' ($evSuper.last_event -ne 'bugcheck') ('last_event=' + $evSuper.last_event)
    Assert-Case 'REAL archive supersession => last event is connection/shutdown (latter wins)' ($evSuper.last_event -in @('connected', 'running', 'shutdown', 'reconnect')) ('last_event=' + $evSuper.last_event)

    $rStopped = Read-LogRange -Path 'C:\kd\out.log' -From 868 -To 891
    $evStopped = Get-KdLastEvent -Lines $rStopped
    Assert-Case 'REAL live stopped C:\kd\out.log:868-891 => stopped' ($evStopped.last_event -eq 'stopped') ('last_event=' + $evStopped.last_event)

    $realLog = Read-KdOutLog -Path 'C:\kd\out.log'
    $evReal = Get-KdLastEvent -Lines $realLog.tail_lines
    Assert-Case 'REAL current C:\kd\out.log tail => last_event reconnect' ($evReal.last_event -eq 'reconnect') ('last_event=' + $evReal.last_event + ' age_s=' + $realLog.age_s + ' lines=' + $realLog.tail_lines.Count)
    Assert-Case 'REAL current C:\kd\out.log tail => bugcheck never wins' ($evReal.last_event -ne 'bugcheck') ('last_event=' + $evReal.last_event)
} catch {
    Add-Finding $r (Next-FindingId) 'REAL log regression cases' ('could not read real kd logs: ' + $_.Exception.Message) $_.Exception.Message 'unit test must exercise real archive excerpts'
}

# ---------- 4. ordering edges end-to-end: parser -> classifier ----------
$dirFreshBugcheck = New-FixtureDir -Name 'fresh_bugcheck' -Fixture 'kd_bugcheck' -AgeSeconds 5
$log = Read-KdOutLog -Path (Join-Path $dirFreshBugcheck 'out.log')
$ev = Get-KdLastEvent -Lines $log.tail_lines
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge $log.age_s -LastEvent $ev.last_event -BugcheckCode $ev.bugcheck_code)
Assert-Case 'e2e: fresh bugcheck fixture => KD_BUGCHECK' ($v.state -eq 'KD_BUGCHECK') ('state=' + $v.state + ' last_event=' + $ev.last_event + ' age=' + $log.age_s)

$dirReboot = New-FixtureDir -Name 'fresh_bugcheck_reboot' -Fixture 'kd_bugcheck_reboot' -AgeSeconds 5
$log = Read-KdOutLog -Path (Join-Path $dirReboot 'out.log')
$ev = Get-KdLastEvent -Lines $log.tail_lines
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge $log.age_s -LastEvent $ev.last_event -BugcheckCode $ev.bugcheck_code)
Assert-Case 'e2e: bugcheck then .reboot/Shutdown/Waiting => NOT KD_BUGCHECK' ($v.state -ne 'KD_BUGCHECK') ('state=' + $v.state + ' last_event=' + $ev.last_event)
Assert-Case 'e2e: bugcheck then reboot => REBOOTING_OR_UNKNOWN' ($v.state -eq 'REBOOTING_OR_UNKNOWN') ('state=' + $v.state)

$dirShut = New-FixtureDir -Name 'fresh_bugcheck_shutdown' -Fixture 'kd_bugcheck_shutdown' -AgeSeconds 5
$log = Read-KdOutLog -Path (Join-Path $dirShut 'out.log')
$ev = Get-KdLastEvent -Lines $log.tail_lines
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge $log.age_s -LastEvent $ev.last_event)
Assert-Case 'e2e: bugcheck then Shutdown => NOT KD_BUGCHECK' ($v.state -ne 'KD_BUGCHECK') ('state=' + $v.state + ' last_event=' + $ev.last_event)

$log = Read-KdOutLog -Path (Join-Path $dirShut 'out.log')
$staleDir = New-FixtureDir -Name 'stale_bugcheck' -Fixture 'kd_bugcheck' -AgeSeconds 10000
$logStale = Read-KdOutLog -Path (Join-Path $staleDir 'out.log')
$evStale = Get-KdLastEvent -Lines $logStale.tail_lines
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge $logStale.age_s -LastEvent $evStale.last_event -BugcheckCode $evStale.bugcheck_code)
Assert-Case 'e2e: stale out.log (age>KdFreshSeconds) => NOT KD_BUGCHECK' ($v.state -ne 'KD_BUGCHECK') ('state=' + $v.state + ' age=' + $logStale.age_s)

$logStopped = Read-KdOutLog -Path (Join-Path $fixtures 'kd_stopped\out.log')
$evStopped = Get-KdLastEvent -Lines $logStopped.tail_lines
$v = Get-StateOf (New-Evidence -OutlogExists $true -OutlogAge 5 -LastEvent $evStopped.last_event)
Assert-Case 'e2e: break-in after last >>> g => KD_STOPPED' ($v.state -eq 'KD_STOPPED') ('state=' + $v.state + ' last_event=' + $evStopped.last_event)

$logRunning = Read-KdOutLog -Path (Join-Path $fixtures 'kd_running\out.log')
$evRunning = Get-KdLastEvent -Lines $logRunning.tail_lines
$v = Get-StateOf (New-Evidence -KdProcess $true -OutlogExists $true -OutlogAge 5 -LastEvent $evRunning.last_event)
Assert-Case 'e2e: >>> g after break-in => running/under-kd' ($evRunning.last_event -eq 'running' -and $v.state -eq 'WINDOWS_UP_UNDER_KD') ('last_event=' + $evRunning.last_event + ' state=' + $v.state)

# ---------- 5. report-level tests with -KdDir override (no real tablet) ----------
function Invoke-ReportSafe {
    param([hashtable]$Params)
    try { return (Invoke-DevStatusReport @Params) } catch { Add-Finding $r (Next-FindingId) 'Invoke-DevStatusReport' ('threw exception: ' + $_.Exception.Message) $_.Exception.Message 'must not throw; report unavailable checks gracefully'; return $null }
}
$baseParams = @{
    TabletIp = '127.0.0.1'; TabletMac = '02:00:00:00:00:00'; SshPath = 'C:\nope\ssh.exe'
    SshKeyPath = 'C:\nope\key'; SshKnownHostsPath = 'C:\nope\known_hosts'; AdbSerial = 'ELISH_SERIAL'
    FastbootPath = 'C:\nope\fastboot.exe'; KdFreshSeconds = 900
}

# in.txt present: must be reported, must not change state
$inTxtDir = New-FixtureDir -Name 'in_txt_case' -Fixture 'kd_waiting' -AgeSeconds 5
$p1 = $baseParams.Clone(); $p1['KdDir'] = $inTxtDir
$repNoIn = Invoke-ReportSafe -Params $p1
$inTxtPath = Join-Path $inTxtDir 'in.txt'
New-Item -ItemType File -Path $inTxtPath -Force | Out-Null
$p2 = $baseParams.Clone(); $p2['KdDir'] = $inTxtDir
$repIn = Invoke-ReportSafe -Params $p2
if ($null -ne $repNoIn -and $null -ne $repIn) {
    Assert-Case 'report: in.txt absent => kd.in_txt=false' ($repNoIn.kd.in_txt -eq $false) ('in_txt=' + $repNoIn.kd.in_txt)
    Assert-Case 'report: in.txt present => kd.in_txt=true (reported)' ($repIn.kd.in_txt -eq $true) ('in_txt=' + $repIn.kd.in_txt)
    Assert-Case 'report: in.txt present => age reported' ($repIn.kd.in_txt_age_s -ge 0) ('in_txt_age_s=' + $repIn.kd.in_txt_age_s)
    Assert-Case 'report: in.txt present does not change state' ($repNoIn.state -eq $repIn.state) ('without_in.txt=' + $repNoIn.state + ' with_in.txt=' + $repIn.state)
    Assert-Case 'report: state is valid enum value' ($repIn.state -in @('ANDROID', 'FASTBOOT', 'WINDOWS_UP', 'WINDOWS_UP_UNDER_KD', 'KD_STOPPED', 'KD_BUGCHECK', 'REBOOTING_OR_UNKNOWN', 'ABSENT')) ('state=' + $repIn.state)
}

# empty kd dir => ABSENT/unknown, no crash
$emptyDir = Join-Path $tmp 'empty_kd'
Ensure-Dir $emptyDir
$p3 = $baseParams.Clone(); $p3['KdDir'] = $emptyDir
$repEmpty = Invoke-ReportSafe -Params $p3
if ($null -ne $repEmpty) {
    Assert-Case 'report: empty KdDir => kd.outlog_exists=false' ($repEmpty.kd.outlog_exists -eq $false) ('outlog_exists=' + $repEmpty.kd.outlog_exists)
    Assert-Case 'report: empty KdDir => state ABSENT/unknown' ($repEmpty.state -in @('ABSENT', 'REBOOTING_OR_UNKNOWN')) ('state=' + $repEmpty.state)
}

# missing tools: explicit nonexistent paths => unavailable, no crash
$p4 = $baseParams.Clone()
$p4['KdDir'] = $emptyDir
$p4['AdbPath'] = 'C:\nope\adb.exe'
$p4['FastbootPath'] = 'C:\nope\fastboot.exe'
$p4['SshPath'] = 'C:\nope\ssh.exe'
$repMissing = Invoke-ReportSafe -Params $p4
if ($null -ne $repMissing) {
    Assert-Case 'report: fake -AdbPath => adb.available=false' ($repMissing.adb.available -eq $false) ('available=' + $repMissing.adb.available + ' state=' + $repMissing.adb.state)
    Assert-Case 'report: fake -AdbPath => adb.state=unavailable' ($repMissing.adb.state -eq 'unavailable') ('state=' + $repMissing.adb.state)
    Assert-Case 'report: fake -FastbootPath => fastboot.available=false' ($repMissing.fastboot.available -eq $false) ('available=' + $repMissing.fastboot.available)
    Assert-Case 'report: fake tools do not crash (valid state)' ($repMissing.state -in @('ANDROID', 'FASTBOOT', 'WINDOWS_UP', 'WINDOWS_UP_UNDER_KD', 'KD_STOPPED', 'KD_BUGCHECK', 'REBOOTING_OR_UNKNOWN', 'ABSENT')) ('state=' + $repMissing.state)
    Assert-Case 'report: required blocks present with fake tools' ($null -ne $repMissing.adb -and $null -ne $repMissing.fastboot -and $null -ne $repMissing.windows -and $null -ne $repMissing.kd) 'adb/fastboot/windows/kd present'
}

# fresh bugcheck fixture through -KdDir => report KD_BUGCHECK (ssh unreachable here)
$p5 = $baseParams.Clone(); $p5['KdDir'] = $dirFreshBugcheck
$repBug = Invoke-ReportSafe -Params $p5
if ($null -ne $repBug) {
    Assert-Case 'report: -KdDir fresh bugcheck => kd.last_event=bugcheck' ($repBug.kd.last_event -eq 'bugcheck') ('last_event=' + $repBug.kd.last_event + ' age=' + $repBug.kd.outlog_age_s)
    Assert-Case 'report: -KdDir fresh bugcheck => state KD_BUGCHECK' ($repBug.state -eq 'KD_BUGCHECK') ('state=' + $repBug.state)
}

# Invoke-ReadonlyCommand with a nonexistent tool: graceful error object, no throw
try {
    $rr = Invoke-ReadonlyCommand -FilePath 'C:\nope\adb.exe' -Arguments 'devices'
    Assert-Case 'Invoke-ReadonlyCommand: missing tool => exit_code -1' ($rr.exit_code -eq -1) ('exit_code=' + $rr.exit_code + ' stderr=' + $rr.stderr)
    Assert-Case 'Invoke-ReadonlyCommand: missing tool => stderr "tool not found"' ($rr.stderr -eq 'tool not found') ('stderr=' + $rr.stderr)
} catch {
    Assert-Case 'Invoke-ReadonlyCommand: missing tool does not throw' $false $_.Exception.Message
}
$adbMissing = Get-AdbEvidence -AdbPath ''
Assert-Case 'Get-AdbEvidence: empty path => available=false/unavailable' ((-not $adbMissing.available) -and ($adbMissing.state -eq 'unavailable')) ('available=' + $adbMissing.available + ' state=' + $adbMissing.state)

# ConvertTo-AsciiText must strip non-ASCII (Cyrillic) and never throw
$mix = 'abc' + [char]0x0416 + 'def' + [char]0x00E9
$ascii = ConvertTo-AsciiText -Text $mix
Assert-Case 'ConvertTo-AsciiText strips non-ASCII' ((Find-FirstNonAscii -Bytes ([System.Text.Encoding]::GetEncoding(28591).GetBytes($ascii))) -lt 0) ('in=[abc' + [char]0x0416 + 'def] out=[' + $ascii + ']')

# ---------- 6. ARP MAC remap => ip_source=arp (synthetic child process) ----------
$arpOut = Join-Path $tmp 'arp-remap.stdout'
$arpErr = Join-Path $tmp 'arp-remap.stderr'
$arpChild = Invoke-CapturedProcess -FilePath (Get-PowerShellExe) `
    -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'lib\Unit-ArpRemap.ps1'), '-ScriptPath', $scriptPath) `
    -WorkingDirectory $tmp -TimeoutMs 60000 -StdOutPath $arpOut -StdErrPath $arpErr
$arpText = $arpChild.StdOutText.Trim()
Add-Evidence $r ('arp-remap child exit=' + $arpChild.ExitCode + ' out=' + $arpText)
$arpJson = $null
try { $arpJson = $arpText | ConvertFrom-Json } catch { }
if ($null -eq $arpJson) {
    Add-Finding $r (Next-FindingId) 'unit:ARP-remap' 'could not parse ARP remap child output' ('stdout=' + $arpText + ' stderr=' + $arpChild.StdErrText.Trim()) 'Get-WindowsEvidence must expose ip/ip_source'
} else {
    Assert-Case 'ARP: MAC found at different IP => arp_match=true' ($arpJson.arp_match -eq $true) ('arp_match=' + $arpJson.arp_match)
    Assert-Case 'ARP: MAC remap => ip_source=arp' ($arpJson.ip_source -eq 'arp') ('ip_source=' + $arpJson.ip_source)
    Assert-Case 'ARP: MAC remap => ip=remapped address' ($arpJson.ip -eq '192.0.2.99') ('ip=' + $arpJson.ip)
}

# ---------- summary ----------
Add-Evidence $r ('unit cases: pass=' + $script:pass + ' fail=' + $script:fail)
$r.Metrics['pass'] = $script:pass
$r.Metrics['fail'] = $script:fail
Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-unit.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
