param([switch]$Rollback)
$ErrorActionPreference = 'Stop'
$state = Join-Path $PSScriptRoot 'wer-policy-before.json'
Start-Transcript -LiteralPath (Join-Path $PSScriptRoot 'wer-policy.log') -Append | Out-Null
try {
    $part = Get-Partition -DriveLetter G
    $disk = Get-Disk -Number $part.DiskNumber
    if ($disk.FriendlyName -ne 'Qualcomm MMC Storage' -or $disk.Size -ne 125501964288 -or
        $disk.BusType -ne 'USB' -or $part.PartitionNumber -ne 36 -or $part.Size -ne 70472675328) {
        throw 'Unexpected G: target'
    }
    $mount = "ElishWer_$PID"
    $hive = 'G:\Windows\System32\config\SOFTWARE'
    if (-not (Test-Path -LiteralPath $state)) { Get-FileHash -LiteralPath $hive }
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SOFTWARE load failed' }
    try {
        $registry = [Microsoft.Win32.Registry]::LocalMachine
        $path = "$mount\Policies\Microsoft\Windows\Windows Error Reporting"
        $key = $registry.CreateSubKey($path)
        try {
            if ($Rollback) {
                $saved = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
                if ($saved.Present) { $key.SetValue('Disabled',[int]$saved.Value,'DWord') }
                else { $key.DeleteValue('Disabled',$false) }
                $expected = $saved.Value
            } else {
                if (-not (Test-Path -LiteralPath $state)) {
                    $previous = $key.GetValue('Disabled')
                    if ($null -ne $previous -and $key.GetValueKind('Disabled') -ne 'DWord') {
                        throw 'Unexpected policy type'
                    }
                    @{ Present=($null -ne $previous); Value=$previous } | ConvertTo-Json |
                        Set-Content -LiteralPath $state -Encoding ASCII
                }
                $expected = 1
                $key.SetValue('Disabled',$expected,'DWord')
            }
            $key.Flush()
            $actual = $key.GetValue('Disabled')
            if ($actual -ne $expected) { throw 'WER policy verification failed' }
            "WER_POLICY_VERIFIED Disabled=$actual"
        } finally { $key.Dispose() }
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SOFTWARE unload failed' }
    }
    'OFFLINE_POLICY_SAVED'
} finally { Stop-Transcript | Out-Null }
