# QA check 4: live run - exit code, runtime, JSON first line, schema/types, ASCII stdout,
# per-check ms <= 3000, two-run consistency, CWD cleanliness, reality cross-check.
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'LIVE-RUN'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
$runDir = Join-Path $OutDir 'run'
Ensure-Dir $runDir
$expectedStates = @('ANDROID', 'FASTBOOT', 'WINDOWS_UP', 'WINDOWS_UP_UNDER_KD', 'KD_STOPPED', 'KD_BUGCHECK', 'REBOOTING_OR_UNKNOWN', 'ABSENT')

function Compare-JsonNode {
    param($A, $B, [string]$Path = '$', [System.Collections.ArrayList]$Diffs = $null)
    if ($null -eq $Diffs) { $Diffs = New-Object System.Collections.ArrayList }
    if ($null -eq $A -and $null -eq $B) { return $Diffs }
    if ($null -eq $A -or $null -eq $B) { [void]$Diffs.Add(($Path + ': ' + (Get-TextJson $A) + ' vs ' + (Get-TextJson $B))); return $Diffs }
    $aObj = $A -is [System.Management.Automation.PSCustomObject]
    $bObj = $B -is [System.Management.Automation.PSCustomObject]
    if ($aObj -and $bObj) {
        $aNames = @($A.PSObject.Properties | ForEach-Object { $_.Name })
        $bNames = @($B.PSObject.Properties | ForEach-Object { $_.Name })
        foreach ($n in ($aNames + $bNames | Sort-Object -Unique)) {
            $hasA = $aNames -contains $n; $hasB = $bNames -contains $n
            if (-not $hasA) { [void]$Diffs.Add(($Path + '.' + $n + ': MISSING-in-run1')); continue }
            if (-not $hasB) { [void]$Diffs.Add(($Path + '.' + $n + ': MISSING-in-run2')); continue }
            Compare-JsonNode -A $A.$n -B $B.$n -Path ($Path + '.' + $n) -Diffs $Diffs | Out-Null
        }
        return $Diffs
    }
    if (($A -is [System.Collections.IEnumerable]) -and -not ($A -is [string]) -and -not $aObj) {
        $aArr = @($A); $bArr = @($B)
        if ($aArr.Count -ne $bArr.Count) { [void]$Diffs.Add(($Path + ': array length ' + $aArr.Count + ' vs ' + $bArr.Count)); return $Diffs }
        for ($i = 0; $i -lt $aArr.Count; $i++) { Compare-JsonNode -A $aArr[$i] -B $bArr[$i] -Path ($Path + '[' + $i + ']') -Diffs $Diffs | Out-Null }
        return $Diffs
    }
    if ((Get-TextJson $A) -ne (Get-TextJson $B)) { [void]$Diffs.Add(($Path + ': ' + (Get-TextJson $A) + ' vs ' + (Get-TextJson $B))) }
    return $Diffs
}

function Test-OneRun {
    param($Result, $Run, [string]$Label)
    Add-Evidence $Result ('--- ' + $Label + ' ---')
    if ($Run.TimedOut) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label ('process did not finish within ' + 120000 + ' ms') ('timedOut=True') 'make script terminate quickly' ; return $null }
    Add-Evidence $Result ($Label + ' exitCode=' + $Run.ExitCode + ' wallMs=' + $Run.DurationMs + ' stdoutBytes=' + $Run.StdOutBytes.Length + ' stderrBytes=' + $Run.StdErrBytes.Length)
    if ($Run.ExitCode -ne 0) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label ('non-zero exit code ' + $Run.ExitCode) ('stderr=' + $Run.StdErrText.Trim()) 'exit 0 after producing a report' }
    if ($Run.StdErrText.Trim().Length -gt 0) {
        $sev = 'WARN'
        if ($Run.StdErrText -match '(?i)(exception|error|cannot|failed)') { $sev = 'ERROR' }
        Add-Evidence $Result ($Label + ' stderr ' + $sev + ': ' + ($Run.StdErrText.Trim() -replace "`r?`n", ' | '))
    }
    $nonAscii = Find-FirstNonAscii -Bytes $Run.StdOutBytes -StartIndex 0
    if ($nonAscii -ge 0) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label ('stdout contains non-ASCII byte at offset ' + $nonAscii) ('byte=0x' + $Run.StdOutBytes[$nonAscii].ToString('X2')) 'emit ASCII only (transliterate/avoid localized tool output)' }
    else { Add-Evidence $Result ($Label + ' stdout: pure ASCII (' + $Run.StdOutBytes.Length + ' bytes)') }

    $firstLine = Get-FirstLine -Text $Run.StdOutText
    Add-Evidence $Result ($Label + ' firstLineLength=' + $firstLine.Length)
    $json = $null
    try { $json = $firstLine | ConvertFrom-Json } catch { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label ('first stdout line is not valid JSON: ' + $_.Exception.Message) ('firstLine=' + $firstLine.Substring(0, [Math]::Min(200, $firstLine.Length))) 'emit exactly one compact JSON object as line 1' }
    if ($null -eq $json) { return $null }
    Write-Utf8NoBom -Path (Join-Path $runDir ($Label + '.json')) -Text (($json | ConvertTo-Json -Depth 10) + "`r`n")
    Write-Utf8NoBom -Path (Join-Path $runDir ($Label + '.stdout.txt')) -Text $Run.StdOutText

    # required top-level keys / types
    foreach ($key in @('state', 'reason', 'adb', 'fastboot', 'windows', 'kd')) {
        if (-not ($json.PSObject.Properties.Name -contains $key)) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON') ('required key missing: ' + $key) ('keys=' + ($json.PSObject.Properties.Name -join ',')) 'add the key per output contract' }
    }
    if ($json.PSObject.Properties.Name -contains 'state') {
        if ($json.state -isnot [string]) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.state') 'state is not a string' ('type=' + $json.state.GetType().Name) 'state must be a string enum value' }
        elseif ($expectedStates -notcontains $json.state) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.state') ('state not in the 8-state enum: ' + $json.state) ('value=' + $json.state) ('use one of ' + ($expectedStates -join '/')) }
        else { Add-Evidence $Result ($Label + ' state=' + $json.state) }
    }
    if ($json.PSObject.Properties.Name -contains 'reason') {
        if ($json.reason -isnot [string]) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.reason') 'reason is not a string' ('type=' + $json.reason.GetType().Name) 'reason must be a non-empty string' }
        elseif ($json.reason.Trim().Length -eq 0) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.reason') 'reason is empty' ('value=""') 'give a short non-empty ASCII reason' }
    }
    foreach ($key in @('adb', 'fastboot', 'windows', 'kd')) {
        if ($json.PSObject.Properties.Name -contains $key) {
            $v = $json.$key
            if ($null -eq $v -or (Get-TextJson $v) -eq 'null') { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.' + $key) ('object is null') ('value=null') ('provide a ' + $key + ' object') }
            elseif ($v -is [string] -or $v -is [int] -or $v -is [bool]) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON.' + $key) 'expected an object' ('type=' + $v.GetType().Name) ('make ' + $key + ' a JSON object') }
            else { Add-Evidence $Result ($Label + ' ' + $key + '=' + (Get-TextJson $v)) }
        }
    }

    # per-check ms <= 3000
    $msFields = Find-MsFields -Node $json
    Add-Evidence $Result ($Label + ' msFields=' + $msFields.Count + ' values=' + (($msFields | ForEach-Object { $_.Path + '=' + $_.Value }) -join ' '))
    foreach ($mf in $msFields) {
        if ($mf.Value -gt 3000) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON ' + $mf.Path) ('per-check time exceeds 3000 ms: ' + $mf.Value) ('value=' + $mf.Value) 'enforce hard per-check timeout <= 3000 ms' }
        if ($mf.Value -lt 0) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) ($Label + ' JSON ' + $mf.Path) ('negative ms value: ' + $mf.Value) ('value=' + $mf.Value) 'fix timing field' }
    }

    # summary after JSON
    $allLines = @($Run.StdOutText -split "`r?`n")
    $summaryLines = @($allLines | Select-Object -Skip 1 | Where-Object { $_.Trim().Length -gt 0 })
    Add-Evidence $Result ($Label + ' summaryLines=' + $summaryLines.Count)
    if ($summaryLines.Count -lt 1) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label 'no human-readable summary after the JSON line' ('stdout lines=' + $allLines.Count) 'print a short ASCII human summary after the JSON line' }
    else { Add-Evidence $Result ($Label + ' summary: ' + (($summaryLines | Select-Object -First 6) -join ' || ')) }

    # CWD must stay clean
    $cwdCheck = Test-CwdUntouched -Cwd $Run.Cwd
    Add-Evidence $Result ($Label + ' cwd=' + $Run.Cwd + ' filesCreated=' + $cwdCheck.Count + ' [' + ($cwdCheck.Names -join ',') + ']')
    if ($cwdCheck.Count -gt 0) { Add-Finding $Result ('F' + ($Result.Findings.Count + 2)) $Label 'script created files in its working directory' ($cwdCheck.Names -join ',') 'no filesystem writes at runtime' }

    return $json
}

$run1 = Invoke-DevStatus -ScriptPath $scriptPath -OutDir $runDir -Label 'run1'
$json1 = Test-OneRun -Result $r -Run $run1 -Label 'run1'
$run2 = Invoke-DevStatus -ScriptPath $scriptPath -OutDir $runDir -Label 'run2'
$json2 = Test-OneRun -Result $r -Run $run2 -Label 'run2'

if ($null -ne $json1 -and $null -ne $json2) {
    $v1 = Get-ConsistencyView -Node $json1
    $v2 = Get-ConsistencyView -Node $json2
    $diffs = Compare-JsonNode -A $v1 -B $v2
    if ($diffs.Count -gt 0) {
        Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'live runs' 'two consecutive runs are not consistent (apart from time/age/ms fields)' ((($diffs | Select-Object -First 8) -join '; ')) 'make report deterministic'
    } else { Add-Evidence $r 'two runs consistent after removing time/age/ms fields' }

    # reality cross-check for this host (verified independently: ssh echo ok works, adb/fastboot empty, kd absent)
    $state = $json1.state
    if ($state -notin @('WINDOWS_UP', 'WINDOWS_UP_UNDER_KD')) {
        Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'JSON.state' ('state ' + $state + ' contradicts reality: Windows OpenSSH `ssh user@192.0.2.1 echo ok` returns ok, adb devices/fastboot devices empty, kd process absent') ('state=' + $state) 'classify WINDOWS_UP family when ssh echo ok succeeds'
    } else { Add-Evidence $r ('reality cross-check OK: state=' + $state + ' (ssh echo ok verified independently)') }
    if ($state -eq 'WINDOWS_UP') { Add-Evidence $r 'sanity: exact state WINDOWS_UP as expected (kd process absent, out.log stale, ssh echo ok)' }
    else { Add-Evidence $r ('sanity WARN: expected exact WINDOWS_UP on this host, observed ' + $state + ' (kd state may have changed; recorded as evidence)') }

    # evidence sub-fields cross-check (best effort; names per contract are windows.ssh/windows.ping/adb.present/kd.present)
    function Find-Field {
        param($Obj, [string]$Name)
        if ($null -eq $Obj) { return $null }
        if ($Obj -is [System.Management.Automation.PSCustomObject]) {
            foreach ($p in $Obj.PSObject.Properties) {
                if ($p.Name -ieq $Name) { return $p.Value }
                $v = Find-Field -Obj $p.Value -Name $Name
                if ($null -ne $v) { return $v }
            }
        }
        return $null
    }
    $sshVal = Find-Field -Obj $json1.windows -Name 'ssh'
    $pingVal = Find-Field -Obj $json1.windows -Name 'ping'
    if ($null -ne $sshVal -and $sshVal -ne $true) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'JSON.windows.ssh' ('ssh evidence is not true while `ssh echo ok` succeeds') ('value=' + $sshVal) 'report ssh=true' }
    if ($null -eq $sshVal) { Add-Evidence $r 'note: no windows.ssh boolean found (naming differs)' } else { Add-Evidence $r ('windows.ssh=' + $sshVal) }
    if ($null -ne $pingVal) { Add-Evidence $r ('windows.ping=' + $pingVal + ' (ICMP is blocked in this sandbox, ping=false is expected)') }
}

$r.Metrics['run1WallMs'] = $run1.DurationMs
$r.Metrics['run2WallMs'] = $run2.DurationMs
Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-run.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
