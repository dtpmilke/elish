# Core functions for kd-send.ps1. Host-side only; does not create a debugger or target process.

function Resolve-KdSendCommand {
    param([string]$Command, [bool]$AllowContinue)

    if ($null -eq $Command) { throw 'Command is required.' }
    if ($Command -match '[\r\n\0]') { throw 'A request must contain exactly one physical line.' }
    $c = $Command.Trim()
    if (-not $c) { throw 'Empty command.' }

    if ($AllowContinue) {
        if ($c -cne 'g') { throw '-AllowContinue only permits the exact standalone command g.' }
        return @{ Command = 'g'; Kind = 'continue' }
    }

    if ($c -match '^(?i:g)(?:\s|$|;)') { throw 'g requires the separate -AllowContinue switch.' }
    foreach ($part in ($c -split ';')) {
        if ($part.Trim() -match '^(?i:g)(?:\s|$)') { throw 'g is forbidden inside compound commands.' }
    }
    return @{ Command = $c; Kind = 'ordinary' }
}

function Test-KdAckInSuffix {
    param(
        [Parameter(Mandatory=$true)][string]$LogPath,
        [Parameter(Mandatory=$true)][long]$OffsetBytes,
        [Parameter(Mandatory=$true)][string]$Marker
    )
    if (-not (Test-Path -LiteralPath $LogPath -PathType Leaf)) { return $false }
    $stream = [IO.File]::Open($LogPath, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        if ($OffsetBytes -lt 0 -or $OffsetBytes -gt $stream.Length) { return $false }
        [void]$stream.Seek($OffsetBytes, [IO.SeekOrigin]::Begin)
        $reader = New-Object IO.StreamReader($stream, [Text.Encoding]::UTF8)
        try { $suffix = $reader.ReadToEnd() } finally { $reader.Dispose() }
    } finally { $stream.Dispose() }
    # kdwrap writes the full one-line request as a >>> pre-send echo, and KD may
    # echo the compound input as `kd> command; .echo MARKER`. Neither is an ACK.
    # Accept only a whole output line containing the marker, optionally after
    # zero or more KD prompts (`kd>` / `4: kd>`); no command text or semicolon is allowed.
    $escaped = [regex]::Escape($Marker)
    foreach ($line in ($suffix -split "`r?`n")) {
        if ($line -match '^\s*>>>') { continue }
        if ($line -match ('^\s*(?:(?:\d+:\s*)?kd>\s*)*' + $escaped + '\s*$')) { return $true }
    }
    return $false
}

function Write-KdJsonCreateNew {
    param([string]$Path, [object]$Value)
    $json = ConvertTo-Json -InputObject $Value -Depth 8
    $encoding = New-Object Text.UTF8Encoding($false)
    $stream = New-Object IO.FileStream($Path, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::Read)
    try {
        $writer = New-Object IO.StreamWriter($stream, $encoding)
        try { $writer.Write($json); $writer.Flush() } finally { $writer.Dispose() }
    } finally { $stream.Dispose() }
}

function Invoke-KdSend {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$KdDir,
        [Parameter(Mandatory=$true)][string]$Command,
        [switch]$AllowContinue,
        [ValidateRange(1,3600)][int]$TimeoutSeconds = 30,
        [ValidateRange(50,5000)][int]$PollMilliseconds = 200
    )

    $resolved = Resolve-KdSendCommand -Command $Command -AllowContinue:$AllowContinue.IsPresent
    $root = [IO.Path]::GetFullPath($KdDir)
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { throw "KD directory does not exist: $root" }
    $inputPath = Join-Path $root 'in.txt'
    $breakPath = Join-Path $root 'break'
    $logPath = Join-Path $root 'out.log'
    $lockPath = Join-Path $root '.kd-send.lock'
    $requestsPath = Join-Path $root 'requests'

    $lock = $null
    $tempPath = $null
    $published = $false
    $completed = $false
    $id = [Guid]::NewGuid().ToString('N')
    $ack = "__KD_ACK_$id`_END__"
    $requestPath = Join-Path $requestsPath "$id.json"
    $resultPath = Join-Path $requestsPath "$id.result.json"
    $blockPath = Join-Path $root 'blocked-request.json'

    try {
        try { $lock = New-Object IO.FileStream($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
        catch { throw "Another kd-send writer holds the exclusive lock: $lockPath" }

        if (Test-Path -LiteralPath $blockPath) { throw "Prior request timed out; manual inspection and recovery required: $blockPath" }
        if (Test-Path -LiteralPath $inputPath) { throw "Refusing existing pending command: $inputPath" }
        if (Test-Path -LiteralPath $breakPath) { throw "Refusing existing break request: $breakPath" }
        if (-not (Test-Path -LiteralPath $logPath -PathType Leaf)) { throw "KD output log not found: $logPath" }

        $offset = ([IO.FileInfo]$logPath).Length
        $record = [ordered]@{
            RequestId = $id
            CreatedUtc = [DateTime]::UtcNow.ToString('o')
            Kind = $resolved.Kind
            Command = $resolved.Command
            Ack = if ($resolved.Kind -eq 'ordinary') { $ack } else { $null }
            LogPath = $logPath
            LogOffsetBytes = $offset
            PayloadEncoding = 'UTF-8 without BOM'
            Payload = if ($resolved.Kind -eq 'ordinary') { "$($resolved.Command); .echo $ack" } else { 'g' }
        }
        New-Item -ItemType Directory -Path $requestsPath -Force | Out-Null
        Write-KdJsonCreateNew -Path $requestPath -Value $record

        # Refuse to clobber a producer/wrapper file which appeared after the initial check.
        if (Test-Path -LiteralPath $blockPath) { throw "Prior request timed out; manual inspection and recovery required: $blockPath" }
        if (Test-Path -LiteralPath $inputPath) { throw "Refusing existing pending command: $inputPath" }
        if (Test-Path -LiteralPath $breakPath) { throw "Refusing existing break request: $breakPath" }

        $payload = [string]$record.Payload + "`r`n"
        $tempPath = Join-Path $root ".in.$id.tmp"
        $encoding = New-Object Text.UTF8Encoding($false)
        [IO.File]::WriteAllText($tempPath, $payload, $encoding)
        # Same-directory rename is atomic on this volume and fails if in.txt exists.
        [IO.File]::Move($tempPath, $inputPath)
        $published = $true
        $tempPath = $null

        $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
        do {
            $consumed = -not (Test-Path -LiteralPath $inputPath)
            if ($resolved.Kind -eq 'ordinary') {
                $acked = Test-KdAckInSuffix -LogPath $logPath -OffsetBytes $offset -Marker $ack
                if ($consumed -and $acked) {
                    $result = [ordered]@{ RequestId=$id; State='acknowledged'; Consumed=$true; Ack=$ack; LogOffsetBytes=$offset; CompletedUtc=[DateTime]::UtcNow.ToString('o') }
                    Write-KdJsonCreateNew -Path $resultPath -Value $result
                    $completed = $true
                    return $result
                }
            } elseif ($consumed) {
                $result = [ordered]@{ RequestId=$id; State='dispatched_not_completed'; Consumed=$true; Ack=$null; LogOffsetBytes=$offset; CompletedUtc=[DateTime]::UtcNow.ToString('o') }
                Write-KdJsonCreateNew -Path $resultPath -Value $result
                $completed = $true
                return $result
            }
            Start-Sleep -Milliseconds $PollMilliseconds
        } while ([DateTime]::UtcNow -lt $deadline)

        $stillPending = Test-Path -LiteralPath $inputPath
        if ($resolved.Kind -eq 'ordinary') {
            $result = [ordered]@{ RequestId=$id; State='timeout_unknown'; Consumed=(-not $stillPending); Ack=$null; LogOffsetBytes=$offset; CompletedUtc=[DateTime]::UtcNow.ToString('o') }
        } else {
            $result = [ordered]@{ RequestId=$id; State='timeout_dispatch_unknown'; Consumed=(-not $stillPending); Ack=$null; LogOffsetBytes=$offset; CompletedUtc=[DateTime]::UtcNow.ToString('o') }
        }
        $block = [ordered]@{ RequestId=$id; State=$result.State; CreatedUtc=[DateTime]::UtcNow.ToString('o'); InputStillPending=$stillPending; RequestPath=$requestPath; ResultPath=$resultPath; LogPath=$logPath; LogOffsetBytes=$offset; Recovery='manual inspection only; sender does not clear this block' }
        Write-KdJsonCreateNew -Path $blockPath -Value $block
        Write-KdJsonCreateNew -Path $resultPath -Value $result
        return $result
    } finally {
        if ($published -and -not $completed -and -not (Test-Path -LiteralPath $blockPath)) {
            Write-KdJsonCreateNew -Path $blockPath -Value ([ordered]@{
                RequestId = $id
                State = 'exception_or_interruption_unknown'
                CreatedUtc = [DateTime]::UtcNow.ToString('o')
                RequestPath = $requestPath
                LogOffsetBytes = $offset
                Recovery = 'Inspect exact request and target state before manually reconciling this block'
            })
        }
        if ($tempPath -and (Test-Path -LiteralPath $tempPath)) { Remove-Item -LiteralPath $tempPath -Force }
        if ($lock) { $lock.Dispose() }
    }
}



