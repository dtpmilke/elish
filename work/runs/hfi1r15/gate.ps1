function Read-R15BootReceipt([string]$ResultDir, [string]$Run, [string]$BootId) {
    $path = Join-Path $ResultDir 'boot-started.json'
    if (![IO.File]::Exists($path)) { return }
    $receipt = [IO.File]::ReadAllText($path) | ConvertFrom-Json
    if ($receipt.run -cne $Run -or $receipt.logger -cne "ElishFrame15-$Run" -or $receipt.mode -cne 'debug') { return }
    $boot = [datetimeoffset]::Parse($BootId, [cultureinfo]::InvariantCulture)
    $recorded = [datetimeoffset]$receipt.boot_utc
    if ($recorded.UtcTicks -ne $boot.UtcTicks) { return }
    if (![IO.Path]::IsPathRooted($receipt.etl)) { return }
    $etl = [IO.Path]::GetFullPath($receipt.etl)
    if ([IO.Path]::GetDirectoryName($etl) -ine [IO.Path]::GetFullPath($ResultDir) -or
        [IO.Path]::GetFileName($etl) -notmatch '^frame\.etl(\.\d+)?$') { return }
    return $receipt
}

function Invoke-R15DiskGate {
    param([Parameter(Mandatory)][string]$ResultDir,
          [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
          [Parameter(Mandatory)][string]$BootId,
          [string]$ReaderPath = "$PSScriptRoot/etl-proof-arm64.exe",
          [long]$PrefixLimit = 512MB)
    $receipt = Read-R15BootReceipt $ResultDir $Run $BootId
    if (!$receipt -or ![IO.File]::Exists($receipt.etl)) { return }
    Read-R15FileProof $ResultDir $receipt $BootId $ReaderPath $PrefixLimit
}

function Read-R15FileProof([string]$ResultDir, $Receipt, [string]$BootId, [string]$ReaderPath, [long]$PrefixLimit) {
    $temp = Join-Path $ResultDir ('disk-check-' + [guid]::NewGuid().ToString('N') + '.etl')
    try {
        # Bound the copy at open time; the kernel can continue appending past this prefix.
        $share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
        $source = [IO.File]::Open($receipt.etl, 'Open', 'Read', $share)
        try {
            $available = $source.Length
            $size = [Math]::Min($available, $PrefixLimit)
            if ($size -lt 65536) { return }
            $snapshot = [IO.File]::Open($temp, 'CreateNew', 'Write', 'None')
            try {
                $buffer = New-Object byte[] 65536
                $remaining = $size
                while ($remaining -gt 0) {
                    $read = $source.Read($buffer, 0, [Math]::Min([long]$buffer.Length,$remaining))
                    if (!$read) { return }
                    $snapshot.Write($buffer, 0, $read)
                    $remaining -= $read
                }
                $snapshot.Flush($true)
            } finally { $snapshot.Dispose() }
        } finally { $source.Dispose() }
        # OpenTrace/ProcessTrace checks the embedded session name and decodes event headers
        # from this file only. Neither a live session nor a provider declaration qualifies.
        $row = & $ReaderPath $temp $receipt.logger
        if ($LASTEXITCODE -ne 0 -or $row -notmatch '^(\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$') { return }
        $decoded = [ordered]@{
            run=$receipt.run; logger=$receipt.logger; boot_utc=$BootId; source_etl=$receipt.etl
            provider='802ec45a-1e99-4b83-9920-87c98277ba9d'
            event_id=[int]$Matches[1]; event_version=[int]$Matches[2]; opcode=[int]$Matches[3]
            pid=[long]$Matches[4]; tid=[long]$Matches[5]; event_filetime=[long]$Matches[6]
            event_utc=[datetime]::FromFileTimeUtc([long]$Matches[6]).ToString('o')
            trace_started_utc=[datetime]::FromFileTimeUtc([long]$Matches[7]).ToString('o')
            source_bytes_at_open=$available; proof_file='disk-proof.etl'; proof_bytes=$size
            proof_sha256=(Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash
            verified_utc=[datetime]::UtcNow.ToString('o')
        }
        if ([datetimeoffset]$decoded.event_utc -lt [datetimeoffset]$BootId) { return }
        [IO.File]::Move($temp,(Join-Path $ResultDir 'disk-proof.etl'))
        return [pscustomobject]$decoded
    } catch [IO.IOException] {
        # ETW may still be creating/flushing its file. The caller has a bounded retry.
        Write-Verbose $_.Exception.Message
        return
    } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
}
