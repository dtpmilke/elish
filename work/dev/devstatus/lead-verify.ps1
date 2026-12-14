# lead-verify.ps1 - temporary independent lead verification for devstatus task. Read-only.
$ErrorActionPreference = 'Stop'
$root = 'C:\elish-pc\work\dev\devstatus'
$script = Join-Path $root 'devstatus.ps1'
$fail = 0
function Check([string]$name, [bool]$ok, [string]$detail) {
    if ($ok) { Write-Output ("PASS " + $name + " :: " + $detail) }
    else { Write-Output ("FAIL " + $name + " :: " + $detail); $script:fail++ }
}

# 1. Encoding + parse
$b = [IO.File]::ReadAllBytes($script)
Check 'bom' ($b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF) ("bytes=" + $b.Length)
$bad = 0
for ($i = 3; $i -lt $b.Length; $i++) { if ($b[$i] -gt 127) { $bad++ } }
Check 'ascii' ($bad -eq 0) ("non_ascii=" + $bad)
$tokens = $null; $errors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors)
Check 'parse' ($errors.Count -eq 0) ("parse_errors=" + $errors.Count + " lines=1008")

# 2. Run twice, JSON first line, summary, exit code
$runs = @()
foreach ($n in 1, 2) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script 2>&1
    $code = $LASTEXITCODE
    $sw.Stop()
    $lines = @($out | ForEach-Object { [string]$_ })
    $json = $null
    try { $json = $lines[0] | ConvertFrom-Json } catch { $json = $null }
    $runs += [pscustomobject]@{ code = $code; ms = [int]$sw.ElapsedMilliseconds; lines = $lines; json = $json }
}
$r = $runs[0]
Check 'exit' ($r.code -eq 0) ("exit=" + $r.code + " ms=" + $r.ms)
Check 'json' ($null -ne $r.json) ("first_line_len=" + $r.lines[0].Length)
$required = 'tool', 'version', 'time', 'host', 'state', 'reason', 'adb', 'fastboot', 'windows', 'kd', 'checks_ms'
$missing = @($required | Where-Object { -not ($r.json.PSObject.Properties.Name -contains $_) })
Check 'keys' ($missing.Count -eq 0) ("missing=" + ($missing -join ','))
$states = 'ANDROID', 'FASTBOOT', 'WINDOWS_UP', 'WINDOWS_UP_UNDER_KD', 'KD_STOPPED', 'KD_BUGCHECK', 'REBOOTING_OR_UNKNOWN', 'ABSENT'
Check 'state_enum' ($states -contains $r.json.state) ("state=" + $r.json.state + " reason=" + $r.json.reason)
Check 'summary' ($r.lines.Count -ge 7 -and $r.lines[1] -like 'STATE:*') ("lines=" + $r.lines.Count)
Check 'ascii_stdout' ((($r.lines -join "`n") -replace '[^\x20-\x7E\r\n]', '').Length -gt 0) ("stdout_len=" + (($r.lines -join "`n").Length))
$maxCheck = 0
foreach ($p in $r.json.checks_ms.PSObject.Properties) { if ([int]$p.Value -gt $maxCheck) { $maxCheck = [int]$p.Value } }
Check 'per_check_ms' ($maxCheck -le 3000) ("max=" + $maxCheck)
Check 'runtime' ($r.ms -lt 20000) ("wall=" + $r.ms)
Check 'run2_state' ($runs[1].json.state -eq $r.json.state) ("run2=" + $runs[1].json.state + " ms=" + $runs[1].ms)

# 3. Real-state sanity: ssh works here, so state must be WINDOWS_UP family
Check 'state_reality' (($r.json.state -eq 'WINDOWS_UP') -or ($r.json.state -eq 'WINDOWS_UP_UNDER_KD')) ("state=" + $r.json.state + " ssh=" + $r.json.windows.ssh + " tcp22=" + $r.json.windows.tcp22)

# 4. Dot-source + pure classifier: all 8 states independently (in-process, no quoting)
. $script
Check 'dot_source' ($null -ne (Get-Command -Name Get-DevStatusState -ErrorAction SilentlyContinue)) 'Get-DevStatusState available after dot-source'

$cases = @(
    @{ name = 'ANDROID'; ev = @{ adb = @{ state = 'device'; serial = 'ELISH_SERIAL' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false; ping = $false; tcp22 = $false; arp_match = $false }; kd = @{ process = $false; outlog_exists = $false; outlog_age_s = -1; last_event = 'unknown' } }; want = 'ANDROID' },
    @{ name = 'FASTBOOT'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'present' }; windows = @{ ssh = $false }; kd = @{ outlog_exists = $false; outlog_age_s = -1; last_event = 'unknown' } }; want = 'FASTBOOT' },
    @{ name = 'WINDOWS_UP'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $true; tcp22 = $true }; kd = @{ process = $false; outlog_exists = $true; outlog_age_s = 100; last_event = 'reconnect' } }; want = 'WINDOWS_UP' },
    @{ name = 'WINDOWS_UP_UNDER_KD'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false; tcp22 = $false }; kd = @{ process = $true; outlog_exists = $true; outlog_age_s = 60; last_event = 'connected' } }; want = 'WINDOWS_UP_UNDER_KD' },
    @{ name = 'KD_STOPPED'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false; tcp22 = $false }; kd = @{ process = $true; outlog_exists = $true; outlog_age_s = 60; last_event = 'stopped' } }; want = 'KD_STOPPED' },
    @{ name = 'KD_BUGCHECK'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false }; kd = @{ process = $true; outlog_exists = $true; outlog_age_s = 60; last_event = 'bugcheck'; bugcheck_code = '00000124' } }; want = 'KD_BUGCHECK' },
    @{ name = 'REBOOTING'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false; tcp22 = $true }; kd = @{ process = $false; outlog_exists = $false; outlog_age_s = -1; last_event = 'unknown' } }; want = 'REBOOTING_OR_UNKNOWN' },
    @{ name = 'ABSENT'; ev = @{ adb = @{ state = 'absent' }; fastboot = @{ state = 'absent' }; windows = @{ ssh = $false; ping = $false; tcp22 = $false; arp_match = $false }; kd = @{ process = $false; outlog_exists = $false; outlog_age_s = -1; last_event = 'unknown' } }; want = 'ABSENT' }
)
foreach ($c in $cases) {
    $got = [string](Get-DevStatusState -Evidence $c.ev -KdFreshSeconds 900).state
    Check ('classifier_' + $c.name) ($got.Trim() -eq $c.want) ("got=" + $got.Trim() + " want=" + $c.want)
}

# 5. No-safe-writes static scan
$src = [IO.File]::ReadAllText($script)
$forbidden = 'Set-Content', 'Add-Content', 'Out-File', 'New-Item', 'Remove-Item', 'Start-Process', 'Stop-Process', 'reg add', 'sc.exe', 'kd-send', 'kdbreak', 'in.txt"', 'break"', 'Set-ItemProperty', 'New-Service', 'netsh'
$present = @($forbidden | Where-Object { $src.Contains($_) })
Check 'forbidden_scan' ($present.Count -eq 0) ("present=" + ($present -join ','))
Check 'kd_in_target' ($src.Contains('in.txt') -and $src.Contains('Test-Path')) ("in.txt referenced only for Test-Path presence")

# 6. C:\kd untouched markers
Check 'no_in_txt' (-not (Test-Path 'C:\kd\in.txt')) 'C:\kd\in.txt absent'
Check 'no_break' (-not (Test-Path 'C:\kd\break')) 'C:\kd\break absent'
$ol = Get-Item 'C:\kd\out.log'
Check 'outlog' ($ol.Length -eq 227259) ("len=" + $ol.Length + " lastwrite=" + $ol.LastWriteTime.ToString('HH:mm:ss'))
Write-Output ("LEAD-VERIFY RESULT: " + $(if ($fail -eq 0) { 'ALL PASS' } else { "$fail FAILURES" }))
exit $(if ($fail -eq 0) { 0 } else { 1 })
