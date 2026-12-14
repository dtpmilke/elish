param(
    [Parameter(Mandatory)][string]$Directory,
    [ValidateRange(1,600)][int]$Seconds=120,
    [switch]$OneFrame
)
$ErrorActionPreference='Stop'
$probe=Join-Path $PSScriptRoot 'oneframe-arm64.exe'
if ($OneFrame -and (!(Test-Path -LiteralPath $probe) -or $Seconds -lt 50 -or
    [Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0)) {
    throw 'OneFrame requires an interactive desktop, the ARM64 probe and at least 50 seconds'
}
$out=New-Item -ItemType Directory -Path $Directory -ErrorAction Stop
$etl=Join-Path $out.FullName 'frame.etl'
$session='ElishFrame-'+[guid]::NewGuid().ToString('N')
$providers=Join-Path $out.FullName 'providers.txt'
@('{802ec45a-1e99-4b83-9920-87c98277ba9d} 0x8000001 5',
  '{ca11c036-0102-4a2d-a6ad-f03cfed5d3c9} 0xffffffffffffffff 5') | Set-Content $providers -Encoding ascii
& logman.exe create trace $session -ets -o $etl -pf $providers -bs 64 -nb 32 128 -ft 00:00:01 -f bin -max 512
if ($LASTEXITCODE) {throw 'ETW start failed'}
try {
    "Started $session $etl" | Tee-Object (Join-Path $out.FullName 'started.txt')
    if ($OneFrame) {
        $child=Start-Process -FilePath $probe -PassThru -WorkingDirectory $out.FullName -NoNewWindow `
            -RedirectStandardOutput (Join-Path $out.FullName 'oneframe.log') `
            -RedirectStandardError (Join-Path $out.FullName 'oneframe.stderr')
        $child.Id | Set-Content (Join-Path $out.FullName 'oneframe.pid')
    }
    Start-Sleep -Seconds $Seconds
} finally {
    & logman.exe stop $session -ets
    if ($LASTEXITCODE) {throw 'ETW stop failed; keep the ETL as partial'}
    'stopped' | Set-Content (Join-Path $out.FullName 'stopped.txt')
}
