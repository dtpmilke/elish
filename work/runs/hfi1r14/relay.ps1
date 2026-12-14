param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run)
$ErrorActionPreference = 'Stop'
$folder = Split-Path $PSScriptRoot -Leaf
if ($folder -notin @("r14-$Run","r15-$Run")) { throw 'Run path mismatch' }
$version = $folder.Substring(1,2)
$out = Join-Path $PSScriptRoot 'result'
$clock = [Diagnostics.Stopwatch]::StartNew()
$startupTimeout = if ($version -eq '15') { 660 } else { 180 }
function Send-Bytes([string]$kind,[string]$file) {
    [Console]::WriteLine("$kind " + [Convert]::ToBase64String([IO.File]::ReadAllBytes($file)))
    [Console]::Out.Flush()
}
while (![IO.File]::Exists("$out/started.json")) {
    if ([IO.File]::Exists("$out/exit.txt")) {
        if ($version -eq '15') { [Console]::WriteLine('NO_SERIES'); return }
        throw 'Capture ended before ETW startup was verified'
    }
    if ($clock.Elapsed.TotalSeconds -ge $startupTimeout) {
        if ($version -eq '15') { [Console]::WriteLine('NO_SERIES'); return }
        throw 'Logon recorder did not publish startup'
    }
    Start-Sleep -Milliseconds 25
}
$started = [IO.File]::ReadAllText("$out/started.json") | ConvertFrom-Json
if ($started.run -ne $Run -or $started.logger -ne "ElishFrame${version}-$Run") { throw 'ETW run identity mismatch' }
if ($version -eq '15') { Send-Bytes 'PROOF' "$out/disk-proof.json" }
Send-Bytes 'STARTED' "$out/started.json"
$sent = $false
$clock.Restart()
while ($clock.Elapsed.TotalSeconds -lt 360) {
    $done = [IO.File]::Exists("$out/exit.txt")
    if (!$sent -and [IO.File]::Exists("$out/first-gap.txt")) {
        $sent = $true
        $marker = [IO.File]::ReadAllText("$out/first-gap.txt")
        $stamp = [regex]::Match($marker,'\bdetected_qpc=(\d+)\b')
        $freq = [regex]::Match($marker,'\bqpc_frequency=(\d+)\b')
        $now = [Diagnostics.Stopwatch]::GetTimestamp()
        $fresh = $false
        if ($stamp.Success -and $freq.Success -and [long]$freq.Groups[1].Value -eq [Diagnostics.Stopwatch]::Frequency) {
            $age = ($now - [long]$stamp.Groups[1].Value) / [double][Diagnostics.Stopwatch]::Frequency
            $fresh = $age -ge 0 -and $age -le 2
        }
        if ($fresh -and !$done -and ![IO.File]::Exists("$out/probe-ended.txt") -and ![IO.File]::Exists("$out/observer.done")) {
            Send-Bytes 'GAP' "$out/first-gap.txt"
            $reply = [Console]::ReadLine()
            if ($reply -notin @('RELEASE','INCOMPLETE')) { throw 'Lost host acknowledgement' }
        } else {
            Send-Bytes 'LATE' "$out/first-gap.txt"
            $reply = 'LATE'
        }
        $anchor = -1
        if ($reply -eq 'RELEASE' -and ![IO.File]::Exists("$out/exit.txt")) {
            try { & "$PSScriptRoot/frame-series-arm64.exe" --resume-etw $Run; $anchor=$LASTEXITCODE }
            catch { $anchor=5 }
        }
        if (!$done -and ![IO.File]::Exists("$out/observer.done")) {
            [IO.File]::WriteAllText("$out/resume-marker-status.txt",[string]$anchor)
            [IO.File]::WriteAllText("$out/observer.done",$reply)
        }
        $clock.Restart()
    }
    if ($done) {
        [Console]::WriteLine('END ' + [IO.File]::ReadAllText("$out/exit.txt").Trim())
        return
    }
    Start-Sleep -Milliseconds 20
}
throw 'No completion receipt from logon recorder'
