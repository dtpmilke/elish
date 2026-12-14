param([Parameter(Mandatory)][string]$Directory,
      [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
      [Parameter(Mandatory)][string]$ProbeSHA256)
$ErrorActionPreference = 'Stop'
$sessionId = [Diagnostics.Process]::GetCurrentProcess().SessionId
if (!$sessionId) { throw 'Interactive desktop required' }
$probe = Join-Path $PSScriptRoot 'frame-series-arm64.exe'
if ((Get-FileHash -LiteralPath $probe).Hash -ne $ProbeSHA256) { throw 'Probe SHA-256 mismatch' }
$out = (New-Item -ItemType Directory -Path $Directory).FullName
$session = "ElishFrame13-$Run"
function Save-Dwm([string]$label) {
    $instances = @(Get-Process dwm | ForEach-Object {
        [ordered]@{pid=$_.Id; session=$_.SessionId; image=$_.ProcessName; start_utc=$_.StartTime.ToUniversalTime().ToString('o')}
    })
    ConvertTo-Json -InputObject $instances | Set-Content "$out/dwm-$label.json" -Encoding UTF8
}
$providers = @(
    '{802ec45a-1e99-4b83-9920-87c98277ba9d} 0x8000001 5'
    '{ca11c036-0102-4a2d-a6ad-f03cfed5d3c9} 0xffffffffffffffff 5'
    '{8c416c79-d49b-4f01-a467-e56d3aa8234c} 0x1000 5'
    '{9e9bba3c-2e38-40cb-99f4-9e8281425164} 0x81 5'
    '{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716} 0x10 5'
    '{c907307d-3a84-4f16-b826-e274b2a1fc61} 0x1 4'
)
$providers | Set-Content "$out/providers.txt" -Encoding ascii
& logman.exe create trace $session -ets -o "$out/frame.etl" -pf "$out/providers.txt" -bs 64 -nb 32 128 -ft 00:00:01 -f bin -max 512
if ($LASTEXITCODE) {throw 'ETW start failed'}
$code = 1
try {
    [ordered]@{session=$session; desktop_session=$sessionId; utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content "$out/started.json" -Encoding UTF8
    Save-Dwm before
    Start-Sleep -Seconds 5
    $child = Start-Process -FilePath $probe -WorkingDirectory $out -PassThru -NoNewWindow -ArgumentList ('"' + $out + '"') -RedirectStandardOutput "$out/stdout.log" -RedirectStandardError "$out/stderr.log"
    $child.Id | Set-Content "$out/series.pid"
    if (!$child.WaitForExit(120000)) {throw 'Probe still active after 120 seconds'}
    $code = $child.ExitCode
    Save-Dwm after
} finally {
    if (Test-Path -LiteralPath "$out/first-gap.txt") {
        $limit = [Diagnostics.Stopwatch]::StartNew()
        while (![IO.File]::Exists("$out/observer.done") -and $limit.Elapsed.TotalSeconds -lt 120) {
            Start-Sleep -Milliseconds 50
        }
    }
    & logman.exe stop $session -ets
    if ($LASTEXITCODE) {throw 'ETW stop failed'}
    "$code" | Set-Content "$out/exit.tmp" -Encoding ascii
    Move-Item -LiteralPath "$out/exit.tmp" -Destination "$out/exit.txt"
}
exit $code
