$script:passed = 0
function Resolve-KdSendCommand([string]$Command, [bool]$AllowContinue) {
  if ($Command -ceq 'g') {
    if (-not $AllowContinue) { throw 'bare g requires -AllowContinue' }
    return [ordered]@{ Kind = 'continue'; Command = 'g' }
  }
  if ($Command -match '(?i)\bg\b\s*;') { throw 'compound g is not allowed' }
  if ($Command -match '[\r\n]') { throw 'multi-line commands are not allowed' }
  if ($Command -match '[^\x20-\x7E]') { throw 'control characters are not allowed' }
  return [ordered]@{ Kind = 'ordinary'; Command = $Command }
}

function Invoke-KdSend {
  param(
    [string]$KdDir = 'C:\kd',
    [Parameter(Mandatory=$true)][string]$Command,
    [switch]$AllowContinue,
    [int]$TimeoutSeconds = 30,
    [int]$PollMilliseconds = 100
  )
  $KdDir = [IO.Path]::GetFullPath($KdDir)
  $inPath = Join-Path $KdDir 'in.txt'
  $requestsDir = Join-Path $KdDir 'requests'
  $lockPath = Join-Path $KdDir '.kd-send.lock'
  $blockedPath = Join-Path $KdDir 'blocked-request.json'
  $statusPath = Join-Path $KdDir 'status.json'
  New-Item -ItemType Directory -Path $requestsDir -Force | Out-Null

  $resolved = Resolve-KdSendCommand -Command $Command -AllowContinue ([bool]$AllowContinue)
  $id = [Guid]::NewGuid().ToString('N')
  $ack = '__KD_ACK_' + $id + '_END__'
  $kind = [string]$resolved.Kind
  $cmdText = [string]$resolved.Command

  $lock = $null
  try { $lock = New-Object IO.FileStream($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
  catch { throw "sender lock unavailable: $($_.Exception.Message)" }
  try {
    if (Test-Path -LiteralPath $blockedPath) { throw 'a previous request is blocked; clear blocked-request.json first' }
    if (Test-Path -LiteralPath $inPath) { throw 'another request is still pending in in.txt' }

    $req = [ordered]@{
      RequestId = $id
      Kind = $kind
      Command = $cmdText
      Ack = $ack
      CreatedUtc = (Get-Date).ToUniversalTime().ToString('o')
    }
    $reqPath = Join-Path $requestsDir ($id + '.json')
    $tmp = $reqPath + '.tmp'
    [IO.File]::WriteAllText($tmp, ($req | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
    Move-Item $tmp $reqPath -Force

    $inObj = [ordered]@{ RequestId = $id; Kind = $kind; Command = $cmdText; Ack = $ack }
    $inTmp = Join-Path $KdDir ('in.txt.tmp.' + $id)
    [IO.File]::WriteAllText($inTmp, ($inObj | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
    Move-Item $inTmp $inPath -Force

    $resultPath = Join-Path $requestsDir ($id + '.result.json')
    $deadline = [DateTime]::Now.AddSeconds($TimeoutSeconds)
    $result = $null
    while ([DateTime]::Now -lt $deadline) {
      if (Test-Path -LiteralPath $resultPath) {
        $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
        Remove-Item -LiteralPath $resultPath -Force -ErrorAction SilentlyContinue
        break
      }
      $wrapperDead = $true
      if (Test-Path -LiteralPath $statusPath) {
        try {
          $st = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
          $updated = [DateTime]::Parse($st.UpdatedUtc).ToUniversalTime()
          $age = ([DateTime]::UtcNow - $updated).TotalSeconds
          if ($age -lt 15) { $wrapperDead = -not [bool](Get-Process -Id ([int]$st.WrapperPid) -ErrorAction SilentlyContinue) }
        } catch { }
      }
      if ($wrapperDead) { throw 'wrapper is dead (status.json stale or wrapper pid gone)' }
      Start-Sleep -Milliseconds $PollMilliseconds
    }
    if (-not $result) {
      $block = [ordered]@{ RequestId = $id; State = 'timeout_unknown'; InputStillPending = (Test-Path -LiteralPath $inPath); CreatedUtc = (Get-Date).ToUniversalTime().ToString('o') }
      [IO.File]::WriteAllText($blockedPath, ($block | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
      return [ordered]@{ RequestId = $id; State = 'timeout_unknown'; Ack = $ack; Consumed = (-not (Test-Path -LiteralPath $inPath)); Output = '' }
    }
    if ($result.State -eq 'timeout' -or ([string]$result.State -like 'nak_*') -or ([string]$result.State -eq 'exception_or_interruption_unknown')) {
      $block = [ordered]@{ RequestId = $id; State = [string]$result.State; InputStillPending = (Test-Path -LiteralPath $inPath); CreatedUtc = (Get-Date).ToUniversalTime().ToString('o') }
      [IO.File]::WriteAllText($blockedPath, ($block | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
    }
    return [ordered]@{ RequestId = $id; State = [string]$result.State; Ack = $ack; Consumed = (-not (Test-Path -LiteralPath $inPath)); Output = [string]$result.Output }
  } finally {
    if ($lock) { $lock.Dispose() }
  }
}
