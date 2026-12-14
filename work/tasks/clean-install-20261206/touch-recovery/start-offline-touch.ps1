$ErrorActionPreference = 'Stop'
$task = 'ElishOfflineTouch-20261207'
$script = Join-Path $PSScriptRoot 'install-offline-peripherals.ps1'
$runlog = Join-Path $PSScriptRoot 'install-touch-verified.log'
Start-Transcript -LiteralPath (Join-Path $PSScriptRoot 'start-touch.log') -Force | Out-Null
try {
    if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) { throw 'Touch task already exists' }
    if (Test-Path -LiteralPath $runlog) { throw 'An earlier touch attempt already has a log' }
    $driver = 'C:\elish-pc\data\xe\elish-release\elish-drivers-1.1\touch\nvtbb.sys'
    $signature = Get-AuthenticodeSignature -FilePath $driver
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Thumbprint -ne 'C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD') {
        throw "Driver signature verification failed in the user session: $($signature.Status)"
    }
    $argument = '-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $script
    $action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument $argument
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName $task -Action $action -Principal $principal | Out-Null
    try {
        Start-ScheduledTask -TaskName $task
        $done = $false
        for ($i=0; $i -lt 50; $i++) {
            $current = Get-ScheduledTask -TaskName $task
            if ($current.State -ne 'Running' -and (Test-Path -LiteralPath $runlog)) { $done = $true; break }
            Start-Sleep -Seconds 1
        }
        if (-not $done) { throw 'Touch task did not finish in time; inspect state before retrying' }
        $result = Get-ScheduledTaskInfo -TaskName $task
        "TOUCH_TASK_EXIT=$($result.LastTaskResult)"
        if ($result.LastTaskResult -ne 0) { throw 'Touch task failed' }
        if (-not (Select-String -LiteralPath $runlog -Pattern '^TOUCH_INSTALLED ')) { throw 'Install marker missing' }
        $disk = @(Get-Disk | Where-Object {
            $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
        })
        if ($disk.Count -ne 1) { throw 'Expected one tablet before dropping the Windows drive letter' }
        $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
        if ($part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or $part.DriveLetter -notmatch '^[A-Z]$') {
            throw 'Unexpected partition before dropping the Windows drive letter'
        }
        & mountvol.exe "$($part.DriveLetter):" /D
        if ($LASTEXITCODE -ne 0) { throw 'Drive letter removal failed' }
        'WINDOWS_DRIVE_LETTER_REMOVED'
    } finally {
        if ((Get-ScheduledTask -TaskName $task).State -ne 'Running') {
            Unregister-ScheduledTask -TaskName $task -Confirm:$false
        }
    }
} catch {
    "START_TOUCH_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
