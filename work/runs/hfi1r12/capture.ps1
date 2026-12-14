[CmdletBinding(DefaultParameterSetName='Record')]
param(
    [Parameter(Mandatory,ParameterSetName='Record')][string]$Directory,
    [Parameter(ParameterSetName='Record')][ValidateRange(50,600)][int]$Seconds=55,
    [Parameter(ParameterSetName='Record')][string]$Probe,
    [Parameter(Mandatory,ParameterSetName='Plan')][switch]$Plan
)
$ErrorActionPreference='Stop'
$providers=@(
    '{802ec45a-1e99-4b83-9920-87c98277ba9d} 0x8000001 5'
    '{ca11c036-0102-4a2d-a6ad-f03cfed5d3c9} 0xffffffffffffffff 5'
    '{8c416c79-d49b-4f01-a467-e56d3aa8234c} 0x1000 5'
    '{9e9bba3c-2e38-40cb-99f4-9e8281425164} 0x81 5'
    '{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716} 0x10 5'
)
if ($Plan) { $providers; return }
if (!$Probe) {$Probe=Join-Path $PSScriptRoot 'oneframe-arm64.exe'}
$sessionId=[Diagnostics.Process]::GetCurrentProcess().SessionId
if (!$sessionId) {throw 'Run in the interactive desktop session'}
if ((Get-FileHash -LiteralPath $Probe -Algorithm SHA256).Hash -ne
    'DE2A32D81F909989DDF37514EAE86073812DF304D82507BA0ACFCBDAAC2B9016') {throw 'Unexpected one-frame probe'}
$out=(New-Item -ItemType Directory -Path $Directory).FullName
$session='ElishFrame12-'+[Guid]::NewGuid().ToString('N')
function Save-DwmSnapshot([string]$label) {
    $instances=@(Get-Process -Name dwm -ErrorAction SilentlyContinue | ForEach-Object {
        $created=$_.StartTime
        $utc=if($created){$created.ToUniversalTime().ToString('o')}
        [ordered]@{pid=$_.Id; session=$_.SessionId; start_utc=$utc; image=$_.ProcessName}
    })
    ConvertTo-Json -InputObject $instances | Set-Content -LiteralPath "$out/dwm-$label.json" -Encoding UTF8
}
$providers | Set-Content -LiteralPath "$out/providers.txt" -Encoding ascii
& logman.exe create trace $session -ets -o "$out/frame.etl" -pf "$out/providers.txt" -bs 64 -nb 32 128 -ft 00:00:01 -f bin -max 512
if ($LASTEXITCODE) {throw 'ETW start failed'}
try {
    [ordered]@{session=$session; desktop_session=$sessionId; utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath "$out/started.json" -Encoding UTF8
    Save-DwmSnapshot before
    $child=Start-Process -FilePath $Probe -PassThru -WorkingDirectory $out -NoNewWindow `
        -RedirectStandardOutput "$out/oneframe.log" -RedirectStandardError "$out/oneframe.stderr"
    $child.Id | Set-Content "$out/oneframe.pid" -Encoding ascii
    Start-Sleep -Seconds $Seconds
    Save-DwmSnapshot after
} finally {
    & logman.exe stop $session -ets
    if ($LASTEXITCODE) {throw 'ETW stop failed; preserve partial ETL'}
    'stopped' | Set-Content "$out/stopped.txt"
}
