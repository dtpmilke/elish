param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
      [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProbeSHA256)
$ErrorActionPreference = 'Stop'
$out = Join-Path $PSScriptRoot 'result'
if (Test-Path -LiteralPath $out) {throw 'Run directory already used'}
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ('-NoProfile -ExecutionPolicy Bypass -File "{0}/capture.ps1" -Directory "{1}" -ProbeSHA256 {2} -Run {3}' -f $PSScriptRoot,$out,$ProbeSHA256,$Run)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$name = "Elish-R13-$Run"
Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $settings | Out-Null
try {
    $sent = $false
    Start-ScheduledTask -TaskName $name
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $nextHealthCheck = 5
    while ($clock.Elapsed.TotalSeconds -lt 210) {
        # The probe publishes the marker before it exits. Read exit first so that
        # a marker published between reads cannot be overtaken by completion.
        $done = [IO.File]::Exists("$out/exit.txt")
        if (!$sent -and [IO.File]::Exists("$out/first-gap.txt")) {
            $bytes = [IO.File]::ReadAllBytes("$out/first-gap.txt")
            [Console]::WriteLine('GAP ' + [Convert]::ToBase64String($bytes))
            [Console]::Out.Flush()
            $sent = $true
            $reply = [Console]::ReadLine()
            if ($reply -notin @('RELEASE','INCOMPLETE')) {throw 'Lost host during KD observation'}
            $anchorCode = -1
            if ($reply -eq 'RELEASE') {
                try {
                    & "$PSScriptRoot/frame-series-arm64.exe" --resume-etw $Run
                    $anchorCode = $LASTEXITCODE
                } catch { $anchorCode = 5 }
            }
            [IO.File]::WriteAllText("$out/resume-marker-status.txt",[string]$anchorCode)
            [IO.File]::WriteAllText("$out/observer.done",'released')
        }
        if ($done) {
            [Console]::WriteLine('END ' + [IO.File]::ReadAllText("$out/exit.txt").Trim())
            return
        }
        if ($clock.Elapsed.TotalSeconds -ge $nextHealthCheck) {
            $nextHealthCheck += 5
            $state = (Get-ScheduledTask -TaskName $name).State
            if ($state -eq 'Ready' -and ![IO.File]::Exists("$out/exit.txt")) {
                $info = Get-ScheduledTaskInfo -TaskName $name
                throw "Interactive capture ended without result, task status $($info.LastTaskResult)"
            }
        }
        Start-Sleep -Milliseconds 20
    }
    throw 'Capture failed to finish within observation window'
} finally {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
}
