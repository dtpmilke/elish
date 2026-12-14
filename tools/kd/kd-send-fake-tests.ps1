$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'kd-send-core.ps1')
$script:passed = 0
function Assert([bool]$Condition, [string]$Message) { if (-not $Condition) { throw "FAIL: $Message" }; $script:passed++; Write-Host "PASS: $Message" }
function New-FakeKdDir {
    $p = Join-Path ([IO.Path]::GetTempPath()) ('kd-send-test-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $p | Out-Null
    [IO.File]::WriteAllText((Join-Path $p 'out.log'), '', (New-Object Text.UTF8Encoding($false)))
    return $p
}
function Remove-FakeKdDir([string]$Path) {
    $tmpRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar))
    $resolved = Resolve-Path -LiteralPath $Path -ErrorAction Stop
    $full = [IO.Path]::GetFullPath($resolved.ProviderPath)
    $parent = [IO.Path]::GetFullPath((Split-Path -Parent $full)).TrimEnd([char[]]@([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar))
    $leaf = Split-Path -Leaf $full
    if ($parent -ine $tmpRoot -or -not $leaf.StartsWith('kd-send-test-',[StringComparison]::Ordinal)) { throw "Refusing recursive delete outside generated test directory: $full" }
    Remove-Item -LiteralPath $full -Recurse -Force
}
function Start-FakeWrapper([string]$InputPath, [string]$LogPath, [string]$Mode) {
    Start-Job -ArgumentList $InputPath,$LogPath,$Mode -ScriptBlock {
        param($inputPath,$logPath,$mode)
        $limit = [DateTime]::UtcNow.AddSeconds(8)
        while ([DateTime]::UtcNow -lt $limit) {
            if (Test-Path -LiteralPath $inputPath) {
                $requestBytes = [IO.File]::ReadAllBytes($inputPath)
                $hasBom = ($requestBytes.Length -ge 3 -and $requestBytes[0] -eq 239 -and $requestBytes[1] -eq 187 -and $requestBytes[2] -eq 191)
                [IO.File]::WriteAllText((Join-Path (Split-Path $inputPath) 'fake-observed-bom.txt'), [string]$hasBom)
                $payload = [Text.Encoding]::UTF8.GetString($requestBytes)
                Remove-Item -LiteralPath $inputPath -Force
                $text = ">>> $($payload.TrimEnd())`r`n"
                if ($mode -eq 'InputEcho') { $text += "4: kd> $($payload.Trim())`r`n" }
                elseif ($mode -eq 'Ack' -and $payload -match '(__KD_ACK_[A-Fa-f0-9]+_END__)') { $text += "4: kd> $($Matches[1])`r`n" }
                [IO.File]::AppendAllText($logPath, $text, (New-Object Text.UTF8Encoding($false)))
                return
            }
            Start-Sleep -Milliseconds 20
        }
        throw 'fake wrapper did not receive a request'
    }
}

# Parser and explicit continue gate.
$x = Resolve-KdSendCommand -Command 'r' -AllowContinue:$false
Assert ($x.Kind -eq 'ordinary') 'ordinary command accepted'
$threw = $false; try { Resolve-KdSendCommand -Command 'g' -AllowContinue:$false | Out-Null } catch { $threw = $true }
Assert $threw 'bare g rejected without explicit allow switch'
$threw = $false; try { Resolve-KdSendCommand -Command 'bl; g' -AllowContinue:$true | Out-Null } catch { $threw = $true }
Assert $threw 'compound g rejected even with explicit allow switch'
$x = Resolve-KdSendCommand -Command 'g' -AllowContinue:$true
Assert ($x.Kind -eq 'continue' -and $x.Command -ceq 'g') 'only exact standalone g is allowlisted'

# An ACK-like string in the existing prefix or in kdwrap's >>> pre-send line is not acknowledgement.
$t = New-FakeKdDir
try {
    $log = Join-Path $t 'out.log'; $marker='__KD_ACK_0123456789abcdef0123456789abcdef_END__'
    [IO.File]::WriteAllText($log, "old $marker`r`n>>> ordinary; .echo $marker`r`n", (New-Object Text.UTF8Encoding($false)))
    $offset = ([IO.FileInfo]$log).Length
    Assert (-not (Test-KdAckInSuffix -LogPath $log -OffsetBytes $offset -Marker $marker)) 'ACK in prefix is excluded by byte offset'
    [IO.File]::AppendAllText($log, "4: kd> r; .echo $marker`r`n", (New-Object Text.UTF8Encoding($false)))
    Assert (-not (Test-KdAckInSuffix -LogPath $log -OffsetBytes $offset -Marker $marker)) 'KD prompt echo of entered compound is not an ACK'
    $pre = [IO.File]::ReadAllBytes($log); $preOffset = $pre.Length
    [IO.File]::AppendAllText($log, "4: kd> $marker`r`n", (New-Object Text.UTF8Encoding($false)))
    Assert (Test-KdAckInSuffix -LogPath $log -OffsetBytes $preOffset -Marker $marker) 'exact ACK in post-offset KD output is accepted'
    [IO.File]::AppendAllText($log, "1: kd> 1: kd> $marker`r`n", (New-Object Text.UTF8Encoding($false)))
    Assert (Test-KdAckInSuffix -LogPath $log -OffsetBytes $preOffset -Marker $marker) 'repeated KD prompts before exact ACK are accepted'
} finally { Remove-FakeKdDir $t }

# Fake wrapper consumes atomically published command and emits an ACK after its pre-send echo.
$t = New-FakeKdDir; $job=$null
try {
    $job = Start-FakeWrapper (Join-Path $t 'in.txt') (Join-Path $t 'out.log') 'Ack'
    $result = Invoke-KdSend -KdDir $t -Command 'vertarget' -TimeoutSeconds 3 -PollMilliseconds 50
    Wait-Job $job -Timeout 3 | Out-Null
    $req = Get-ChildItem (Join-Path $t 'requests') -Filter '*.json' | Select-Object -First 1 | Get-Content -Raw | ConvertFrom-Json
    $payloadPath = Join-Path $t 'out.log'
    Assert ($result.State -eq 'acknowledged' -and $result.Consumed) 'command is confirmed only after consume plus ACK'
    Assert ($result.LogOffsetBytes -eq $req.LogOffsetBytes -and $req.Payload -match '\.echo __KD_ACK_') 'request records byte offset and exact echo payload'
    Assert (-not (Test-Path -LiteralPath (Join-Path $t 'in.txt'))) 'consumed request file is absent after handshake'
    Assert ((Get-Content -LiteralPath (Join-Path $t 'fake-observed-bom.txt')) -eq 'False') 'published command is UTF-8 without BOM'
} finally { if($job){Remove-Job $job -Force -ErrorAction SilentlyContinue}; Remove-FakeKdDir $t }

# Keep the output log open with shared append access while ACK polling reads its suffix.
$t = New-FakeKdDir
try {
    $log = Join-Path $t 'out.log'; $marker='__KD_ACK_11111111111111111111111111111111_END__'
    $offset = ([IO.FileInfo]$log).Length
    $writer = [IO.File]::Open($log, [IO.FileMode]::Open, [IO.FileAccess]::Write, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        [void]$writer.Seek(0, [IO.SeekOrigin]::End)
        $bytes = [Text.Encoding]::UTF8.GetBytes("4: kd> $marker`r`n")
        $writer.Write($bytes, 0, $bytes.Length); $writer.Flush()
        Assert (Test-KdAckInSuffix -LogPath $log -OffsetBytes $offset -Marker $marker) 'ACK suffix can be read while a shared append writer remains open'
    } finally { $writer.Dispose() }
} finally { Remove-FakeKdDir $t }

# An exception while reading the log after atomic publication must persist a block.
$t = New-FakeKdDir
try {
    $log = Join-Path $t 'out.log'
    $exclusiveWriter = [IO.File]::Open($log, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    try {
        $threw = $false; try { Invoke-KdSend -KdDir $t -Command 'vertarget' -TimeoutSeconds 2 -PollMilliseconds 50 | Out-Null } catch { $threw = $true }
        Assert $threw 'sharing violation after publication is surfaced'
    } finally { $exclusiveWriter.Dispose() }
    Assert (Test-Path -LiteralPath (Join-Path $t 'in.txt')) 'published command remains pending after post-publication exception'
    $block = Get-Content -LiteralPath (Join-Path $t 'blocked-request.json') -Raw | ConvertFrom-Json
    Assert ($block.State -eq 'exception_or_interruption_unknown' -and $block.RequestId) 'post-publication exception persists an uncertainty block'
    $threw = $false; try { Invoke-KdSend -KdDir $t -Command 'r' | Out-Null } catch { $threw = $true }
    Assert $threw 'ordinary requests stay refused after post-publication exception'
    $threw = $false; try { Invoke-KdSend -KdDir $t -Command 'g' -AllowContinue | Out-Null } catch { $threw = $true }
    Assert $threw 'g stays refused after post-publication exception'
} finally { Remove-FakeKdDir $t }

# The fake wrapper emits a KD command echo, but not a standalone marker line.
# A wrapper echo alone cannot satisfy the ACK condition; timeout is an explicit unknown, no retry.
$t = New-FakeKdDir; $job=$null
try {
    $job = Start-FakeWrapper (Join-Path $t 'in.txt') (Join-Path $t 'out.log') 'InputEcho'
    $result = Invoke-KdSend -KdDir $t -Command 'lm' -TimeoutSeconds 2 -PollMilliseconds 50
    Wait-Job $job -Timeout 2 | Out-Null
    Assert ($result.State -eq 'timeout_unknown') 'missing KD ACK returns timeout_unknown despite file consumption'
    $block = Get-Content -LiteralPath (Join-Path $t 'blocked-request.json') -Raw | ConvertFrom-Json
    Assert ($block.RequestId -eq $result.RequestId -and $block.InputStillPending -eq $false) 'timeout persists a block record with request ID'
    $threw=$false; try { Invoke-KdSend -KdDir $t -Command 'r' | Out-Null } catch { $threw=$true }
    Assert $threw 'ordinary request is blocked after timeout until manual recovery'
    $threw=$false; try { Invoke-KdSend -KdDir $t -Command 'g' -AllowContinue | Out-Null } catch { $threw=$true }
    Assert $threw 'standalone g is also blocked after timeout'
    $reqCount = @(Get-ChildItem (Join-Path $t 'requests') -Filter '*.json' | Where-Object { $_.Name -notlike '*.result.json' }).Count
    Assert ($reqCount -eq 1) 'blocked retries create no additional request'
    $logs = Get-ChildItem (Join-Path $t 'requests') -Filter '*.result.json'
    Assert ($logs.Count -eq 1) 'timeout is recorded once and not automatically retried'
} finally { if($job){Remove-Job $job -Force -ErrorAction SilentlyContinue}; Remove-FakeKdDir $t }

# Existing pending input/break and an active exclusive writer lock are refused.
$t = New-FakeKdDir
try {
    $in = Join-Path $t 'in.txt'; [IO.File]::WriteAllText($in,'keep')
    $threw=$false; try { Invoke-KdSend -KdDir $t -Command 'r' | Out-Null } catch { $threw=$true }
    Assert ($threw -and [IO.File]::ReadAllText($in) -eq 'keep') 'existing pending input is refused without overwrite'
    Remove-Item -LiteralPath $in
    $break = Join-Path $t 'break'; [IO.File]::WriteAllText($break,'break')
    $threw=$false; try { Invoke-KdSend -KdDir $t -Command 'r' | Out-Null } catch { $threw=$true }
    Assert $threw 'existing break request is refused'
    Remove-Item -LiteralPath $break
    $held = New-Object IO.FileStream((Join-Path $t '.kd-send.lock'), [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    try { $threw=$false; try { Invoke-KdSend -KdDir $t -Command 'r' | Out-Null } catch { $threw=$true }; Assert $threw 'second writer is refused by exclusive lock' } finally { $held.Dispose() }
} finally { Remove-FakeKdDir $t }

# Explicit g dispatch waits only for wrapper consumption and reports that completion is unknown.
$t = New-FakeKdDir; $job=$null
try {
    $job = Start-FakeWrapper (Join-Path $t 'in.txt') (Join-Path $t 'out.log') 'None'
    $result = Invoke-KdSend -KdDir $t -Command 'g' -AllowContinue -TimeoutSeconds 3 -PollMilliseconds 50
    Wait-Job $job -Timeout 3 | Out-Null
    Assert ($result.State -eq 'dispatched_not_completed' -and $null -eq $result.Ack) 'g is separate and never claims completion ACK'
} finally { if($job){Remove-Job $job -Force -ErrorAction SilentlyContinue}; Remove-FakeKdDir $t }

Write-Host "All $passed fake tests passed. No live KD/device operation was performed."


