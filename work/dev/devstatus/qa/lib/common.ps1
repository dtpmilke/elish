# devstatus QA harness - common helpers (ASCII only, PowerShell 5.1 compatible).
# All writes stay under qa/out. Real system paths are read-only.
Set-StrictMode -Off
$ErrorActionPreference = 'Stop'

$script:HarnessRoot = Split-Path -Parent $PSScriptRoot

function Ensure-Dir {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { New-Item -ItemType Directory -Path $Path -Force | Out-Null }
}

function Get-FileBytes {
    param([string]$Path)
    return [System.IO.File]::ReadAllBytes($Path)
}

function Get-BytesText {
    param([byte[]]$Bytes)
    if ($null -eq $Bytes -or $Bytes.Length -eq 0) { return '' }
    return [System.Text.Encoding]::GetEncoding(28591).GetString($Bytes)
}

function Find-FirstNonAscii {
    param([byte[]]$Bytes, [int]$StartIndex = 0)
    if ($null -eq $Bytes) { return -1 }
    for ($i = $StartIndex; $i -lt $Bytes.Length; $i++) { if ($Bytes[$i] -ge 0x80) { return $i } }
    return -1
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($Path, $Text, $enc)
}

function Write-JsonFile {
    param([string]$Path, $Object)
    Ensure-Dir (Split-Path -Parent $Path)
    Write-Utf8NoBom -Path $Path -Text (($Object | ConvertTo-Json -Depth 10) + "`r`n")
}

function Read-JsonFile {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function New-Result {
    param([string]$Check)
    return [pscustomobject]@{
        Check    = $Check
        Passed   = $true
        Findings = New-Object System.Collections.ArrayList
        Evidence = New-Object System.Collections.ArrayList
        Metrics  = [ordered]@{}
    }
}

function Add-Finding {
    param($Result, [string]$Id, [string]$Where, [string]$Problem, [string]$Evidence, [string]$Fix)
    $Result.Passed = $false
    $msg = "{0}: {1} - {2} - evidence: {3} - required fix: {4}" -f $Id, $Where, $Problem, $Evidence, $Fix
    [void]$Result.Findings.Add($msg)
    Write-Host ("FAIL " + $msg) -ForegroundColor Red
}

function Add-Evidence {
    param($Result, [string]$Text)
    [void]$Result.Evidence.Add($Text)
    Write-Host ("  " + $Text)
}

function Format-Result {
    param($Result)
    $verdict = if ($Result.Passed) { 'PASS' } else { 'FAIL' }
    Write-Host ("== {0}: {1} ({2} finding(s)) ==" -f $Result.Check, $verdict, $Result.Findings.Count)
    return $Result
}

# Run a process with stdout/stderr redirected to files (byte-exact capture) and a hard timeout.
# Uses System.Diagnostics.Process directly (Start-Process -PassThru does not expose ExitCode here;
# this is the same pattern devstatus.ps1 itself uses for its read-only probes).
function Invoke-CapturedProcess {
    param(
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory,
        [int]$TimeoutMs = 120000,
        [string]$StdOutPath,
        [string]$StdErrPath
    )
    Ensure-Dir (Split-Path -Parent $StdOutPath)
    if (Test-Path -LiteralPath $StdOutPath) { Remove-Item -LiteralPath $StdOutPath -Force }
    if (Test-Path -LiteralPath $StdErrPath) { Remove-Item -LiteralPath $StdErrPath -Force }
    $argText = (@($ArgumentList) | ForEach-Object {
        $a = [string]$_
        if ($a -match '\s') { '"' + $a + '"' } else { $a }
    }) -join ' '
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $FilePath
    $psi.Arguments = $argText
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    if (-not [string]::IsNullOrWhiteSpace($WorkingDirectory)) { $psi.WorkingDirectory = $WorkingDirectory }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = New-Object System.Diagnostics.Process
    $p.StartInfo = $psi
    $timedOut = $false
    $exitCode = $null
    $outStream = $null
    $errStream = $null
    $tOut = $null
    $tErr = $null
    try {
        $outStream = [System.IO.File]::Create($StdOutPath)
        $errStream = [System.IO.File]::Create($StdErrPath)
        [void]$p.Start()
        $tOut = $p.StandardOutput.BaseStream.CopyToAsync($outStream)
        $tErr = $p.StandardError.BaseStream.CopyToAsync($errStream)
        $finished = $p.WaitForExit($TimeoutMs)
        if (-not $finished) {
            $timedOut = $true
            try { $p.Kill() } catch { }
        }
        $p.WaitForExit()
        try { [void]$tOut.Wait(15000) } catch { }
        try { [void]$tErr.Wait(15000) } catch { }
        if (-not $timedOut) { try { $exitCode = [int]$p.ExitCode } catch { $exitCode = -1 } }
    } catch {
        if ($null -eq $exitCode) { $exitCode = -1 }
    } finally {
        $sw.Stop()
        if ($null -ne $outStream) { try { $outStream.Close() } catch { } }
        if ($null -ne $errStream) { try { $errStream.Close() } catch { } }
        try { $p.Dispose() } catch { }
    }
    $outBytes = @()
    if (Test-Path -LiteralPath $StdOutPath) { $outBytes = Get-FileBytes -Path $StdOutPath }
    $errBytes = @()
    if (Test-Path -LiteralPath $StdErrPath) { $errBytes = Get-FileBytes -Path $StdErrPath }
    return [pscustomobject]@{
        FilePath      = $FilePath
        ExitCode      = $exitCode
        TimedOut      = $timedOut
        DurationMs    = [int]$sw.ElapsedMilliseconds
        StdOutPath    = $StdOutPath
        StdErrPath    = $StdErrPath
        StdOutBytes   = $outBytes
        StdErrBytes   = $errBytes
        StdOutText    = (Get-BytesText -Bytes $outBytes)
        StdErrText    = (Get-BytesText -Bytes $errBytes)
    }
}

function Get-PowerShellExe {
    return (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe')
}

# Run devstatus.ps1 the documented way: powershell -NoProfile -ExecutionPolicy Bypass -File <path>
function Invoke-DevStatus {
    param(
        [string]$ScriptPath,
        [string]$OutDir,
        [string]$Label = 'run',
        [int]$TimeoutMs = 120000
    )
    Ensure-Dir $OutDir
    $cwd = Join-Path $OutDir ('cwd-' + $Label)
    Ensure-Dir $cwd
    Get-ChildItem -LiteralPath $cwd -Force | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    $res = Invoke-CapturedProcess -FilePath (Get-PowerShellExe) `
        -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $ScriptPath) `
        -WorkingDirectory $cwd `
        -TimeoutMs $TimeoutMs `
        -StdOutPath (Join-Path $OutDir ($Label + '.stdout')) `
        -StdErrPath (Join-Path $OutDir ($Label + '.stderr'))
    $res | Add-Member -NotePropertyName Cwd -NotePropertyValue $cwd
    return $res
}

function Test-CwdUntouched {
    param([string]$Cwd)
    $items = @(Get-ChildItem -LiteralPath $Cwd -Force -ErrorAction SilentlyContinue)
    return [pscustomobject]@{ Path = $Cwd; Count = $items.Count; Names = @($items | ForEach-Object { $_.Name }) }
}

# ---------- snapshots ----------

function Get-OutLogInfo {
    param([string]$OutLogPath, [int]$TailBytes = 8192)
    $info = [ordered]@{
        Exists   = $false
        Length   = -1
        TailSha  = ''
        TailText = ''
        ReadOk   = $false
        Error    = ''
    }
    if (-not (Test-Path -LiteralPath $OutLogPath)) { return [pscustomobject]$info }
    $info.Exists = $true
    try {
        $fs = [System.IO.File]::Open($OutLogPath, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
        try {
            $len = $fs.Length
            $info.Length = $len
            $tailLen = [int][Math]::Min([int64]$TailBytes, $len)
            if ($tailLen -gt 0) {
                [void]$fs.Seek(-1 * [int64]$tailLen, [System.IO.SeekOrigin]::End)
                $buf = New-Object byte[] $tailLen
                $read = 0
                while ($read -lt $tailLen) {
                    $n = $fs.Read($buf, $read, $tailLen - $read)
                    if ($n -le 0) { break }
                    $read += $n
                }
                $sha = [System.Security.Cryptography.SHA256]::Create()
                $info.TailSha = ([BitConverter]::ToString($sha.ComputeHash($buf, 0, $read))).Replace('-', '')
                $info.TailText = [System.Text.Encoding]::GetEncoding(28591).GetString($buf, 0, $read)
            }
            $info.ReadOk = $true
        } finally { $fs.Close() }
    } catch {
        $info.Error = $_.Exception.Message
    }
    return [pscustomobject]$info
}

function Get-KdSnapshot {
    param([string]$KdDir = 'C:\kd', [string]$SecretsDir = 'C:\elish-pc\secrets')
    $files = @()
    if (Test-Path -LiteralPath $KdDir) {
        $files = @(Get-ChildItem -LiteralPath $KdDir -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
            [pscustomobject]@{
                Rel    = $_.FullName.Substring($KdDir.Length).TrimStart('\')
                IsDir  = [bool]$_.PSIsContainer
                Length = if ($_.PSIsContainer) { [int64](-1) } else { [int64]$_.Length }
                Ticks  = [int64]$_.LastWriteTimeUtc.Ticks
            }
        })
    }
    $flags = [ordered]@{}
    foreach ($n in @('in.txt', 'break', 'blocked-request.json', 'requests\blocked-request.json')) {
        $flags[$n] = [bool](Test-Path -LiteralPath (Join-Path $KdDir $n))
    }
    $secrets = [ordered]@{}
    foreach ($n in @('elish_ed25519', 'known_hosts.elish')) {
        $secrets[$n] = [bool](Test-Path -LiteralPath (Join-Path $SecretsDir $n))
    }
    return [pscustomobject]@{
        CapturedUtc = [DateTime]::UtcNow.ToString('o')
        KdDir       = $KdDir
        Files       = $files
        Flags       = [pscustomobject]$flags
        Secrets     = [pscustomobject]$secrets
        OutLog      = Get-OutLogInfo -OutLogPath (Join-Path $KdDir 'out.log')
    }
}

function Compare-KdSnapshot {
    param($Before, $After)
    $issues = New-Object System.Collections.ArrayList
    $beforeMap = @{}
    foreach ($f in $Before.Files) { $beforeMap[$f.Rel] = $f }
    $afterMap = @{}
    foreach ($f in $After.Files) { $afterMap[$f.Rel] = $f }
    foreach ($k in $afterMap.Keys) {
        if (-not $beforeMap.ContainsKey($k)) { [void]$issues.Add("NEW FILE/DIR: $k (len=$($afterMap[$k].Length) ticks=$($afterMap[$k].Ticks))") }
        else {
            $b = $beforeMap[$k]; $a = $afterMap[$k]
            if ($b.Length -ne $a.Length -or $b.Ticks -ne $a.Ticks -or $b.IsDir -ne $a.IsDir) {
                [void]$issues.Add("MODIFIED: $k before(len=$($b.Length) ticks=$($b.Ticks)) after(len=$($a.Length) ticks=$($a.Ticks))")
            }
        }
    }
    foreach ($k in $beforeMap.Keys) { if (-not $afterMap.ContainsKey($k)) { [void]$issues.Add("REMOVED: $k") } }
    if ($Before.Flags.in.txt -ne $After.Flags.in.txt) { [void]$issues.Add('FLAG in.txt changed to ' + $After.Flags.in.txt) }
    if ($Before.Flags.break -ne $After.Flags.break) { [void]$issues.Add('FLAG break changed to ' + $After.Flags.break) }
    if ($Before.Flags.'blocked-request.json' -ne $After.Flags.'blocked-request.json') { [void]$issues.Add('FLAG blocked-request.json changed to ' + $After.Flags.'blocked-request.json') }
    if ($Before.OutLog.Length -ne $After.OutLog.Length -or $Before.OutLog.TailSha -ne $After.OutLog.TailSha) {
        [void]$issues.Add("out.log CHANGED before(len=$($Before.OutLog.Length) tailsha=$($Before.OutLog.TailSha)) after(len=$($After.OutLog.Length) tailsha=$($After.OutLog.TailSha))")
    }
    return @($issues)
}

function Get-TreeSnapshot {
    param([string]$Root, [string[]]$ExcludeRelPrefixes = @())
    $files = New-Object System.Collections.ArrayList
    if (-not (Test-Path -LiteralPath $Root)) { return @() }
    foreach ($f in (Get-ChildItem -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue)) {
        if ($f.PSIsContainer) { continue }
        $rel = $f.FullName.Substring($Root.Length).TrimStart('\')
        $excluded = $false
        foreach ($p in $ExcludeRelPrefixes) {
            $norm = $p.TrimEnd('\')
            if ($rel -eq $norm -or $rel.StartsWith($norm + '\')) { $excluded = $true; break }
        }
        if ($excluded) { continue }
        [void]$files.Add([pscustomobject]@{ Rel = $rel; Length = [int64]$f.Length; Ticks = [int64]$f.LastWriteTimeUtc.Ticks })
    }
    return @($files)
}

function Compare-TreeSnapshot {
    param($Before, $After)
    $issues = New-Object System.Collections.ArrayList
    $b = @{}; foreach ($f in $Before) { $b[$f.Rel] = $f }
    $a = @{}; foreach ($f in $After) { $a[$f.Rel] = $f }
    foreach ($k in $a.Keys) {
        if (-not $b.ContainsKey($k)) { [void]$issues.Add("NEW: $k (len=$($a[$k].Length))") }
        elseif ($b[$k].Length -ne $a[$k].Length -or $b[$k].Ticks -ne $a[$k].Ticks) { [void]$issues.Add("MODIFIED: $k") }
    }
    foreach ($k in $b.Keys) { if (-not $a.ContainsKey($k)) { [void]$issues.Add("REMOVED: $k") } }
    return @($issues)
}

function Get-ProcessSnapshot {
    param([string[]]$Names = @('ssh', 'ping', 'adb', 'fastboot', 'kd', 'kdwrap', 'windbg'))
    $lower = @($Names | ForEach-Object { $_.ToLowerInvariant() })
    $rows = @()
    foreach ($p in (Get-Process -ErrorAction SilentlyContinue)) {
        if ($lower -contains $p.ProcessName.ToLowerInvariant()) {
            $start = ''
            try { $start = $p.StartTime.ToUniversalTime().ToString('o') } catch { $start = '' }
            $rows += [pscustomobject]@{ Name = $p.ProcessName; Id = $p.Id; StartUtc = $start }
        }
    }
    return @($rows)
}

function Compare-ProcessSnapshot {
    param($Before, $After)
    $beforeIds = @{}; foreach ($p in $Before) { $beforeIds[$p.Id] = $p }
    $new = @()
    foreach ($p in $After) { if (-not $beforeIds.ContainsKey($p.Id)) { $new += $p } }
    return @($new)
}

# Recursively find numeric properties that look like per-check millisecond timings.
# Matches both "<name>_ms" fields and numeric leaves inside a "..._ms" container object.
function Find-MsFields {
    param($Node, [string]$Path = '')
    $found = @()
    if ($null -eq $Node) { return @() }
    if ($Node -is [System.Management.Automation.PSCustomObject]) {
        foreach ($prop in $Node.PSObject.Properties) {
            $p = if ($Path) { $Path + '.' + $prop.Name } else { $prop.Name }
            $found += Find-MsFields -Node $prop.Value -Path $p
        }
        return @($found)
    }
    if ($Node -is [System.Collections.IEnumerable] -and -not ($Node -is [string])) {
        $i = 0
        foreach ($item in $Node) { $found += Find-MsFields -Node $item -Path ($Path + '[' + $i + ']'); $i++ }
        return @($found)
    }
    $isNumeric = ($Node -is [int] -or $Node -is [long] -or $Node -is [double] -or $Node -is [decimal])
    if ($isNumeric -and ($Path -match '(?i)(_ms$|\.ms$|_ms\.|^ms\.)')) {
        $found += [pscustomobject]@{ Path = $Path; Value = $Node }
    }
    return @($found)
}

# Remove timing/age-like properties so two runs can be compared for consistency.
function Get-ConsistencyView {
    param($Node, [int]$Depth = 0)
    if ($Depth -gt 20) { return $Node }
    if ($null -eq $Node) { return $null }
    if ($Node -is [System.Management.Automation.PSCustomObject]) {
        $o = [ordered]@{}
        foreach ($prop in $Node.PSObject.Properties) {
            if ($prop.Name -match '(?i)(ms|_ms$|^age|age_|_age$|^time|_time$|^ts$|timestamp|duration|elapsed|^ts_|_ts$)') { continue }
            $o[$prop.Name] = Get-ConsistencyView -Node $prop.Value -Depth ($Depth + 1)
        }
        return [pscustomobject]$o
    }
    if ($Node -is [System.Collections.IEnumerable] -and -not ($Node -is [string])) {
        $arr = @()
        foreach ($item in $Node) { $arr += Get-ConsistencyView -Node $item -Depth ($Depth + 1) }
        return @($arr)
    }
    return $Node
}

function Get-TextJson {
    param($Object)
    return ($Object | ConvertTo-Json -Depth 12 -Compress)
}

# Extract the first line of a text file (handles CRLF/LF).
function Get-FirstLine {
    param([string]$Text)
    $idx = $Text.IndexOf("`n")
    if ($idx -lt 0) { return $Text.TrimEnd("`r") }
    return $Text.Substring(0, $idx).TrimEnd("`r")
}

function Test-IsAsciiText {
    param([string]$Text)
    foreach ($ch in $Text.ToCharArray()) { if ([int]$ch -ge 128) { return $false } }
    return $true
}
