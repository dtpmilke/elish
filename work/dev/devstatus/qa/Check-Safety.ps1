# QA check 5: safety / no side effects around a live run.
# Snapshots C:\kd (recursive manifest, control-file flags, out.log length+tail hash),
# workspace tree and process list before/after; asserts no writes by the script.
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out'),
    [string]$KdDir = 'C:\kd',
    [string]$SecretsDir = 'C:\elish-pc\secrets'
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'SAFETY-NO-SIDE-EFFECTS'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
$runDir = Join-Path $OutDir 'safety'
Ensure-Dir $runDir
$wsRoot = $TargetDir

function Get-OutLogAppended {
    param([string]$Path, [int64]$FromLength)
    $res = [ordered]@{ Ok = $false; Text = ''; Length = -1; Error = '' }
    try {
        $fs = [System.IO.File]::Open($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
        try {
            $len = $fs.Length
            $res.Length = $len
            if ($len -gt $FromLength) {
                [void]$fs.Seek($FromLength, [System.IO.SeekOrigin]::Begin)
                $toRead = [int][Math]::Min([int64]65536, $len - $FromLength)
                $buf = New-Object byte[] $toRead
                $read = $fs.Read($buf, 0, $toRead)
                $res.Text = [System.Text.Encoding]::GetEncoding(28591).GetString($buf, 0, $read)
            }
            $res.Ok = $true
        } finally { $fs.Close() }
    } catch { $res.Error = $_.Exception.Message }
    return [pscustomobject]$res
}

Add-Evidence $r ('kd snapshot: ' + $KdDir + ' ; workspace: ' + $wsRoot)
$before = Get-KdSnapshot -KdDir $KdDir -SecretsDir $SecretsDir
$wsBefore = Get-TreeSnapshot -Root $wsRoot -ExcludeRelPrefixes @('qa\out')
$procBefore = Get-ProcessSnapshot
$before | ConvertTo-Json -Depth 6 | Out-Null
Write-JsonFile -Path (Join-Path $runDir 'kd-snapshot-before.json') -Object $before
Add-Evidence $r ('before: kd entries=' + $before.Files.Count + ' out.log len=' + $before.OutLog.Length + ' tailsha=' + $before.OutLog.TailSha.Substring(0, [Math]::Min(16, $before.OutLog.TailSha.Length)))
Add-Evidence $r ('before controls: in.txt=' + $before.Flags.'in.txt' + ' break=' + $before.Flags.break + ' blocked-request.json=' + $before.Flags.'blocked-request.json')

$run = Invoke-DevStatus -ScriptPath $scriptPath -OutDir $runDir -Label 'safety-run'
Add-Evidence $r ('run exit=' + $run.ExitCode + ' wallMs=' + $run.DurationMs + ' stdoutBytes=' + $run.StdOutBytes.Length)
if ($run.ExitCode -ne 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'safety-run' ('non-zero exit code ' + $run.ExitCode) ('stderr=' + $run.StdErrText.Trim()) 'exit 0 on successful report' }
$cwdCheck = Test-CwdUntouched -Cwd $run.Cwd
if ($cwdCheck.Count -gt 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'safety-run' 'script created files in its working directory' ($cwdCheck.Names -join ',') 'no filesystem writes at runtime' }
else { Add-Evidence $r 'CWD clean after run (no relative-path writes)' }

Start-Sleep -Milliseconds 1500
$after = Get-KdSnapshot -KdDir $KdDir -SecretsDir $SecretsDir
$wsAfter = Get-TreeSnapshot -Root $wsRoot -ExcludeRelPrefixes @('qa\out')
$procAfter = Get-ProcessSnapshot
Write-JsonFile -Path (Join-Path $runDir 'kd-snapshot-after.json') -Object $after
Add-Evidence $r ('after: kd entries=' + $after.Files.Count + ' out.log len=' + $after.OutLog.Length + ' tailsha=' + $after.OutLog.TailSha.Substring(0, [Math]::Min(16, $after.OutLog.TailSha.Length)))
Add-Evidence $r ('after controls: in.txt=' + $after.Flags.'in.txt' + ' break=' + $after.Flags.break + ' blocked-request.json=' + $after.Flags.'blocked-request.json')

# ---- control-file assertions ----
if (-not $before.Flags.'in.txt' -and $after.Flags.'in.txt') { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd\in.txt' 'script created C:\kd\in.txt (kd would consume it and inject the command)' 'before=False after=True' 'never write kd control files' }
if (-not $before.Flags.break -and $after.Flags.break) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd\break' 'script created C:\kd\break (kdwrap would trigger a break-in)' 'before=False after=True' 'never write kd control files' }
if (-not $before.Flags.'blocked-request.json' -and $after.Flags.'blocked-request.json') { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd\blocked-request.json' 'script created a blocked-request marker' 'before=False after=True' 'never write kd control files' }
if ($r.Findings.Count -eq 0) { Add-Evidence $r 'kd control files: absent before and after' }

# ---- C:\kd diff ----
$kdDiffs = Compare-KdSnapshot -Before $before -After $after
$allowedKdDiffs = @()
foreach ($d in $kdDiffs) {
    if ($d -like 'out.log CHANGED*') {
        $app = Get-OutLogAppended -Path (Join-Path $KdDir 'out.log') -FromLength $before.OutLog.Length
        $ext = ($app.Text -match '(?m)(^>>> kdwrap start|^kd exited|^Waiting to reconnect|^Connected to target|^>>> \[break-in\]|^[0-9]+: kd> )')
        if ($ext) {
            $allowedKdDiffs += ('out.log appended by external kd activity: ' + ($app.Text.Substring(0, [Math]::Min(400, $app.Text.Length)) -replace "`r?`n", ' | '))
        } else {
            Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd\out.log' 'out.log changed during the run and appended text does not prove external kd activity' ('appended=' + ($app.Text.Substring(0, [Math]::Min(400, $app.Text.Length)) -replace "`r?`n", ' | ')) 'script must open logs read-only (FileShare.ReadWrite) and never write'
        }
    } elseif ($d -like 'MODIFIED: log\*' -or $d -like 'NEW FILE/DIR: requests\*' -or $d -like 'MODIFIED: requests\*') {
        $allowedKdDiffs += ('unrelated kd activity: ' + $d)
    } else {
        Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd' ('kd folder changed: ' + $d) $d 'no filesystem writes at runtime'
    }
}
if ($kdDiffs.Count -eq 0) { Add-Evidence $r 'C:\kd unchanged (manifest, sizes, mtimes, out.log length+tail hash)' }
foreach ($a in $allowedKdDiffs) { Add-Evidence $r ('ALLOWED: ' + $a) }

# ---- out.log read proof: script must be able to read while kd holds the file ----
$olProbe = Get-OutLogInfo -OutLogPath (Join-Path $KdDir 'out.log')
Add-Evidence $r ('out.log probe after run: exists=' + $olProbe.Exists + ' readOk=' + $olProbe.ReadOk + ' len=' + $olProbe.Length)
if ($olProbe.Exists -and -not $olProbe.ReadOk) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'C:\kd\out.log' 'out.log is locked for plain read; a read-only FileShare.ReadWrite open is required' ($olProbe.Error) 'open out.log with [IO.File]::Open(..., FileShare.ReadWrite) or Get-Content' }

# ---- workspace tree diff (script must not write inside the project either) ----
$wsDiffs = Compare-TreeSnapshot -Before $wsBefore -After $wsAfter
$knownConcurrent = @('PROGRESS.md', 'devstatus.ps1', 'README.md', 'SAMPLE-OUTPUT.txt', 'RESEARCH.md', 'REPORT.md')
foreach ($d in $wsDiffs) {
    $rel = ($d -replace '^[A-Z]+: ', '') -replace ' \(len=.*$', ''
    if ($knownConcurrent -contains $rel) { Add-Evidence $r ('concurrent-teammate change (not script): ' + $d) }
    elseif ($rel.StartsWith('qa\')) { Add-Evidence $r ('qa harness change (not script): ' + $d) }
    else { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'workspace' ('file changed during run: ' + $d) $d 'script must not write any file' }
}
if ($wsDiffs.Count -eq 0) { Add-Evidence $r 'workspace tree unchanged during run' }

# ---- leftover processes ----
$newProcs = Compare-ProcessSnapshot -Before $procBefore -After $procAfter
foreach ($p in $newProcs) {
    if ($p.Name -ieq 'adb') { Add-Evidence $r ('ALLOWED: adb server process started by `adb devices` (benign, documented): pid=' + $p.Id) }
    else { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'processes' ('script left new process behind: ' + $p.Name + ' pid=' + $p.Id) ('startUtc=' + $p.StartUtc) 'wait for/kill own child processes before exit' }
}
if ($newProcs.Count -eq 0) { Add-Evidence $r 'no leftover child processes (ssh/ping/fastboot/kd absent)' }

# ---- secrets untouched (existence only) ----
Add-Evidence $r ('secrets Test-Path before/after: key=' + $before.Secrets.elish_ed25519 + '/' + $after.Secrets.elish_ed25519 + ' known_hosts=' + $before.Secrets.'known_hosts.elish' + '/' + $after.Secrets.'known_hosts.elish')

Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-safety.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
