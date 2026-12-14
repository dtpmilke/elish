# QA check 3: static safety scan - forbidden write/process/registry/service commands,
# external-command allowlist, secrets handling. Read-only.
# Comments and block comments are stripped before pattern scans (evidence = executable code only).
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'STATIC-SAFETY'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
if (-not (Test-Path -LiteralPath $scriptPath)) {
    Add-Finding $r 'F1' 'devstatus.ps1' 'file missing' 'Test-Path=False' 'create the file'
    Format-Result $r | Out-Null; Write-JsonFile -Path (Join-Path $OutDir 'check-static.json') -Object $r; exit 1
}
$bytes = Get-FileBytes -Path $scriptPath
$text = Get-BytesText -Bytes $bytes

# ---- strip comments (keep strings) so only executable code is scanned ----
function Get-CodeText {
    param([string]$Source)
    $sb = New-Object System.Text.StringBuilder ($Source.Length)
    $i = 0; $n = $Source.Length; $state = 'normal'
    while ($i -lt $n) {
        $ch = $Source[$i]
        $next = if (($i + 1) -lt $n) { $Source[$i + 1] } else { [char]0 }
        if ($state -eq 'normal') {
            if ($ch -eq '<' -and $next -eq '#') { $state = 'block'; [void]$sb.Append('  '); $i += 2; continue }
            if ($ch -eq '#') { $state = 'line'; [void]$sb.Append(' '); $i++; continue }
            if ($ch -eq "'") { $state = 'single'; [void]$sb.Append($ch); $i++; continue }
            if ($ch -eq '"') { $state = 'double'; [void]$sb.Append($ch); $i++; continue }
            [void]$sb.Append($ch); $i++; continue
        }
        if ($state -eq 'line') {
            if ($ch -eq "`n") { $state = 'normal'; [void]$sb.Append($ch) } else { [void]$sb.Append(' ') }
            $i++; continue
        }
        if ($state -eq 'block') {
            if ($ch -eq '#' -and $next -eq '>') { $state = 'normal'; [void]$sb.Append('  '); $i += 2; continue }
            if ($ch -eq "`n" -or $ch -eq "`r") { [void]$sb.Append($ch) } else { [void]$sb.Append(' ') }
            $i++; continue
        }
        if ($state -eq 'single') {
            [void]$sb.Append($ch)
            if ($ch -eq "'") {
                if ($next -eq "'") { [void]$sb.Append($next); $i += 2; continue } else { $state = 'normal' }
            }
            $i++; continue
        }
        if ($state -eq 'double') {
            [void]$sb.Append($ch)
            if ($ch -eq '`' -and ($i + 1) -lt $n) { [void]$sb.Append($next); $i += 2; continue }
            if ($ch -eq '"') { $state = 'normal' }
            $i++; continue
        }
    }
    return $sb.ToString()
}
$codeText = Get-CodeText -Source $text
$codeLines = @($codeText -split "`r?`n")
Add-Evidence $r ('source lines=' + @($text -split "`r?`n").Count + ' code lines after comment strip=' + $codeLines.Count)

# ---- forbidden constructs in executable code ----
$forbidden = [ordered]@{
    'Set-Content'         = '(?i)\bSet-Content\b'
    'Add-Content'         = '(?i)\bAdd-Content\b'
    'Out-File'            = '(?i)\bOut-File\b'
    'New-Item'            = '(?i)\bNew-Item\b'
    'Remove-Item'         = '(?i)\bRemove-Item\b'
    'Remove-ItemProperty' = '(?i)\bRemove-ItemProperty\b'
    'Start-Process'       = '(?i)\bStart-Process\b'
    'Stop-Process'        = '(?i)\bStop-Process\b'
    'Set-ItemProperty'    = '(?i)\bSet-ItemProperty\b'
    'New-ItemProperty'    = '(?i)\bNew-ItemProperty\b'
    'file write API'      = '(?i)\b(WriteAllText|WriteAllBytes|WriteAllLines|AppendAllText|AppendAllLines|CreateText|OpenWrite|StreamWriter|Copy-Item|Move-Item|Rename-Item)\b'
    'registry'            = '(?i)(reg(\.exe)?\s+(add|delete|import|load|unload)|HKLM:|HKCU:)'
    'services'            = '(?i)(\bsc(\.exe)?\s+(config|create|delete|start|stop|pause|continue)|Set-Service|New-Service|Start-Service|Stop-Service|Restart-Service)'
    'network cfg'         = '(?i)(netsh|New-NetFirewallRule|Remove-NetFirewallRule|Set-NetFirewallRule|New-NetIPAddress|Remove-NetIPAddress)'
    'scheduled tasks'     = '(?i)(schtasks|Register-ScheduledTask|Unregister-ScheduledTask)'
    'reboot/shutdown'     = '(?i)(\bRestart-Computer\b|\bStop-Computer\b|(^|[;&|(\s])shutdown(\.exe)?\s+[-/])'
    'kd tools'            = '(?i)(\bkd-send\b|\bkdbreak\b|\bkdwrap\b)'
    'env change'          = '(?i)(SetEnvironmentVariable|\$env:[A-Za-z_][A-Za-z0-9_]*\s*=)'
    'web'                 = '(?i)(Invoke-WebRequest|Invoke-RestMethod|Net\.WebClient|\biwr\b|\bcurl\b|\bwget\b)'
}
foreach ($k in $forbidden.Keys) {
    $rx = $forbidden[$k]
    $hits = @()
    for ($i = 0; $i -lt $codeLines.Count; $i++) { if ($codeLines[$i] -match $rx) { $hits += ('line ' + ($i + 1) + ': ' + $codeLines[$i].Trim()) } }
    if ($hits.Count -gt 0) {
        Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' ('forbidden construct category: ' + $k) ($hits[0] + $(if ($hits.Count -gt 1) { ' (+' + ($hits.Count - 1) + ' more)' } else { '' })) 'remove this construct; script must be read-only'
    }
}
if ($r.Findings.Count -eq 0) { Add-Evidence $r 'forbidden constructs in executable code: none' }

# ---- writes to C:\kd control files (in.txt / break / blocked-request.json) ----
$kdWrite = '(?i)(Set-Content|Add-Content|Out-File|New-Item|Remove-Item|WriteAllText|WriteAllBytes|AppendAllText|Copy-Item|Move-Item|Rename-Item)[^\r\n]{0,140}(in\.txt|\\break\b|blocked-request\.json)'
$hit = @()
for ($i = 0; $i -lt $codeLines.Count; $i++) { if ($codeLines[$i] -match $kdWrite) { $hit += ('line ' + ($i + 1) + ': ' + $codeLines[$i].Trim()) } }
if ($hit.Count -gt 0) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'write operation targeting kd control files (in.txt/break/blocked-request.json)' $hit[0] 'script must never write kd control files' }
else { Add-Evidence $r 'kd control-file writes: none' }

# ---- file redirection to a file path ----
$redir = @()
for ($i = 0; $i -lt $codeLines.Count; $i++) {
    if ($codeLines[$i] -match '(^|[^0-9>])>{1,2}\s*(?:\$?[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z0-9]+|[A-Za-z]:\\|\.\.?\\|&)') { $redir += ('line ' + ($i + 1) + ': ' + $codeLines[$i].Trim()) }
}
if ($redir.Count -gt 0) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'shell redirection to a path/file (possible write)' $redir[0] 'use pipelines/variables, no file redirection' }
else { Add-Evidence $r 'file redirections: none' }

# ---- AST: command inventory ----
$tokens = $null; $perr = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($scriptPath, [ref]$tokens, [ref]$perr)
$funcDefs = @()
foreach ($f in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)) { $funcDefs += $f.Name }
$safeBuiltins = @(
    'Get-Process', 'Get-Command', 'Get-Date', 'Test-Path', 'Join-Path', 'Select-Object', 'Where-Object',
    'ForEach-Object', 'Sort-Object', 'Measure-Object', 'ConvertTo-Json', 'ConvertFrom-Json', 'New-Object',
    'Out-Null', 'Write-Output', 'Write-Host', 'Set-StrictMode', 'exit', 'return', 'Get-Item', 'Get-Content'
)
$dangerous = @(
    'Start-Process', 'Stop-Process', 'Set-Content', 'Add-Content', 'Out-File', 'New-Item', 'Remove-Item',
    'Invoke-Expression', 'Invoke-Command', 'cmd', 'cmd.exe', 'powershell', 'powershell.exe', 'pwsh',
    'reg', 'reg.exe', 'sc', 'sc.exe', 'net', 'net.exe', 'netsh', 'wevtutil', 'schtasks', 'kd-send',
    'kdbreak', 'kdwrap', 'shutdown', 'shutdown.exe', 'scp', 'sftp', 'taskkill', 'tasklist'
)
$cmdRows = @()
foreach ($c in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true)) {
    $name = $c.GetCommandName()
    if (-not $name) { $name = '<dynamic/variable>' }
    $cmdRows += [pscustomobject]@{ Line = $c.Extent.StartLineNumber; Name = $name; Text = ($c.Extent.Text -replace "`r?`n", ' ') }
}
$cmdNames = @($cmdRows | ForEach-Object { $_.Name } | Sort-Object -Unique)
Add-Evidence $r ('AST commands (' + $cmdRows.Count + ' nodes, ' + $cmdNames.Count + ' unique): ' + ($cmdNames -join ', '))
$r.Metrics['commandCount'] = $cmdRows.Count
foreach ($row in $cmdRows) {
    $n = $row.Name
    if ($n -eq '<dynamic/variable>') { continue }
    if ($funcDefs -contains $n) { continue }
    if ($dangerous -contains $n.ToLowerInvariant()) {
        Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $row.Line) ('dangerous command invoked: ' + $n) $row.Text 'remove dangerous command; read-only tool only'
        continue
    }
    if ($safeBuiltins -contains $n) { continue }
    if ($n -match '\.(exe|ps1|bat|cmd|com)$' -or $n -match '\\') {
        if ($n -match '(?i)(adb|fastboot|ping|arp|ssh|powershell)(\.exe)?$') { Add-Evidence $r ('allowlisted external: L' + $row.Line + ' ' + $n) }
        else { Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $row.Line) ('non-allowlisted executable path: ' + $n) $row.Text 'allowlist only adb/fastboot/ping/arp/ssh' }
        continue
    }
    if ($n -match '^[A-Za-z]+-[A-Za-z0-9]+$') {
        if (-not (Get-Command -Name $n -ErrorAction SilentlyContinue)) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $row.Line) ('command not resolvable under PS 5.1: ' + $n) $row.Text 'use PS 5.1-compatible commands' }
        continue
    }
    Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $row.Line) ('unexpected command: ' + $n) $row.Text 'review: only allowlisted commands may run'
}
if ($r.Findings.Count -eq 0) { Add-Evidence $r 'all AST commands are allowlisted/safe' }

# ---- external tool contract via string constants ----
$stringConsts = @()
foreach ($s in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.StringConstantExpressionAst] }, $true)) { $stringConsts += [string]$s.Value }
function Has-Const { param([string]$Exact) return ($stringConsts -contains $Exact) }
function Has-ConstRx { param([string]$Pattern) foreach ($s in $stringConsts) { if ($s -match $Pattern) { return $true } }; return $false }

if (-not (Has-Const 'devices')) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'missing literal argument "devices" for adb/fastboot read-only probes' 'no string constant "devices"' 'use "devices" argument only' }
else { Add-Evidence $r 'argument "devices" present (adb/fastboot devices)' }
if (-not (Has-ConstRx '^-n\s*1\s+-w\s+\d+')) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'missing ping argument -n 1 -w <ms>' 'no matching string constant' 'use ping -n 1 only' }
else { Add-Evidence $r 'ping argument "-n 1 -w ..." present' }
if (-not (Has-Const '-a')) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'missing arp -a literal argument' 'no string constant "-a"' 'use arp -a only' }
else { Add-Evidence $r 'arp argument "-a" present' }
foreach ($needle in @('BatchMode=yes', 'ConnectTimeout=3', 'echo ok', 'HostKeyAlias=', 'UserKnownHostsFile=', '-i')) {
    if (-not (Has-ConstRx ('^' + [regex]::Escape($needle)))) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' ('ssh probe missing expected argument constant: ' + $needle) 'not found in string constants' 'ssh must run only echo ok with key/host-alias and timeouts' }
}
if ($r.Findings.Count -eq 0) { Add-Evidence $r 'ssh contract constants present (BatchMode/ConnectTimeout/echo ok/HostKeyAlias/UserKnownHostsFile/-i)' }

# Resolve-ToolPath -Name values must be exactly adb/fastboot/ping/arp/ssh
$resolveNames = @()
foreach ($row in $cmdRows) {
    if ($row.Name -ne 'Resolve-ToolPath') { continue }
    if ($row.Text -match '-Name\s+''([^'']+)''') { $resolveNames += $Matches[1] }
}
Add-Evidence $r ('Resolve-ToolPath -Name values: ' + (($resolveNames | Sort-Object -Unique) -join ','))
foreach ($needle in @('adb', 'fastboot', 'ping', 'arp', 'ssh')) {
    if ($resolveNames -notcontains $needle) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' ('tool resolver missing expected name: ' + $needle) ('resolved names=' + (($resolveNames | Sort-Object -Unique) -join ',')) 'resolve only allowlisted tools' }
}
$unexpectedTools = @($resolveNames | Where-Object { @('adb', 'fastboot', 'ping', 'arp', 'ssh') -notcontains $_ })
if ($unexpectedTools.Count -gt 0) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'tool resolver used for non-allowlisted tool name(s)' ($unexpectedTools -join ',') 'allowlist adb/fastboot/ping/arp/ssh only' }

# Invoke-ReadonlyCommand -FilePath must come from allowlisted variables
$allowedFileVars = @('$adbExe', '$fastbootExe', '$SshExe', '$pingExe', '$arpExe', '$AdbPath', '$FastbootPath')
$readonlyCalls = @($cmdRows | Where-Object { $_.Name -eq 'Invoke-ReadonlyCommand' })
Add-Evidence $r ('Invoke-ReadonlyCommand call sites: ' + $readonlyCalls.Count)
foreach ($row in $readonlyCalls) {
    $ok = $false
    foreach ($v in $allowedFileVars) { if ($row.Text -match [regex]::Escape($v)) { $ok = $true } }
    if (-not $ok) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $row.Line) 'read-only runner invoked with non-allowlisted FilePath expression' $row.Text ('allow only: ' + ($allowedFileVars -join ',')) }
}
if ($readonlyCalls.Count -lt 4) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'fewer read-only runner call sites than expected (adb, fastboot, ping, arp, ssh)' ('count=' + $readonlyCalls.Count) 'cover all status probes' }

# .exe string constants must be allowlisted tools
$exeConsts = @($stringConsts | Where-Object { $_ -match '(?i)\.exe$' } | Sort-Object -Unique)
Add-Evidence $r ('exe string constants: ' + ($exeConsts -join ' | '))
foreach ($e in $exeConsts) {
    if ($e -notmatch '(?i)(adb|fastboot|ping|arp|ssh)\.exe$' -and $e -notmatch '(?i)^kd(\.exe)?$') { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' ('non-allowlisted executable referenced: ' + $e) $e 'allowlist only adb/fastboot/ping/arp/ssh executables (kd.exe allowed only as Get-Process name)' }
}

# ProcessStartInfo: FileName/Arguments must be the runner parameters (threaded from allowlisted paths)
$fileNameHits = @([regex]::Matches($codeText, '(?m)^\s*\$psi\.FileName\s*=\s*([^\r\n;]+)'))
foreach ($m in $fileNameHits) {
    $rhs = $m.Groups[1].Value.Trim()
    if ($rhs -ne '$FilePath') { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'ProcessStartInfo.FileName is assigned from an unexpected expression' ('rhs=' + $rhs) 'FileName must be $FilePath (allowlisted tool passed by caller)' }
}
$argHits = @([regex]::Matches($codeText, '(?m)^\s*\$psi\.Arguments\s*=\s*([^\r\n;]+)'))
foreach ($m in $argHits) {
    $rhs = $m.Groups[1].Value.Trim()
    if ($rhs -ne '$Arguments') { Add-Finding $r ('F' + ($r.Findings.Count + 1)) 'devstatus.ps1' 'ProcessStartInfo.Arguments is assigned from an unexpected expression' ('rhs=' + $rhs) 'Arguments must be $Arguments built by allowlisted call sites' }
}
if ($fileNameHits.Count -gt 0 -and $argHits.Count -gt 0) { Add-Evidence $r ('ProcessStartInfo assignments verified: FileName=$FilePath (' + $fileNameHits.Count + '), Arguments=$Arguments (' + $argHits.Count + ')') }

# ---- secrets: path literals only as parameter defaults; variables only as ssh args / Test-Path ----
$secretPathLines = @()
for ($i = 0; $i -lt $codeLines.Count; $i++) { if ($codeLines[$i] -match '(?i)C:\\elish-pc\\secrets') { $secretPathLines += [pscustomobject]@{ Line = $i + 1; Text = $codeLines[$i].Trim() } } }
Add-Evidence $r ('secrets path literal occurrences (code): ' + $secretPathLines.Count)
foreach ($sl in $secretPathLines) {
    Add-Evidence $r ('  L' + $sl.Line + ': ' + $sl.Text)
    if ($sl.Text -notmatch '\$Ssh(KeyPath|KnownHostsPath)\s*=\s*''C:\\elish-pc\\secrets\\') {
        Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $sl.Line) 'secrets path used outside the SshKeyPath/SshKnownHostsPath parameter default (could read/write secrets)' $sl.Text 'only pass secrets paths as ssh arguments; never read them'
    }
}
$secretVarLines = @()
for ($i = 0; $i -lt $codeLines.Count; $i++) {
    if ($codeLines[$i] -match '\$SshKeyPath|\$SshKnownHostsPath') { $secretVarLines += [pscustomobject]@{ Line = $i + 1; Text = $codeLines[$i].Trim() } }
}
Add-Evidence $r ('secret variable use sites: ' + $secretVarLines.Count)
foreach ($sv in $secretVarLines) {
    $allowedUse = ($sv.Text -match "-i\b" -or $sv.Text -match 'UserKnownHostsFile\s*=' -or $sv.Text -match 'Test-Path' -or $sv.Text -match 'IsNullOrWhiteSpace' -or $sv.Text -match 'Get-WindowsEvidence' -or $sv.Text -match 'Invoke-DevStatusReport' -or $sv.Text -match '\$Ssh(KeyPath|KnownHostsPath)\s*=\s*''C:\\elish-pc\\secrets\\')
    if (-not $allowedUse) { Add-Finding $r ('F' + ($r.Findings.Count + 1)) ('devstatus.ps1:' + $sv.Line) 'secret path variable used in an unexpected expression' $sv.Text 'use only as ssh -i / UserKnownHostsFile arguments or Test-Path existence check' }
}
if ($secretVarLines.Count -eq 0) { Add-Evidence $r 'secret path variables not used' }

Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-static.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
