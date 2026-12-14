param([ValidateSet('Desktop','Nfsu')][string]$Scenario = 'Desktop')
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$cache = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name EnableSystemCache
if ($cache -ne 1) { throw 'Expected EnableSystemCache=1' }
$status = wpr.exe -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR is not idle' }

$session = 'ElishQcdx-' + [Guid]::NewGuid().ToString('N')
$qcdx = Join-Path $PSScriptRoot 'qcdx.etl'
$gpu = Join-Path $PSScriptRoot 'gpu.etl'
$providerFile = Join-Path $PSScriptRoot 'providers.txt'
foreach ($path in $qcdx,$gpu,$providerFile) {
    if (Test-Path -LiteralPath $path) { throw "Will not overwrite $path" }
}
$guids = @(
    '57e95397-c84e-4f53-9473-56207aaa5938', 'be491bba-e5b9-4ec1-bbc3-d439deb7df48',
    '5412704e-b2e1-4624-8ffd-55777b8f7373', 'e2433fce-972c-4f46-89e1-afdb45cdce66',
    '310a912a-008e-4148-bb92-3db5037b8ca5', 'a77e292c-44cf-4821-907a-93ac09231a2d',
    'af531841-da56-4e11-87ee-1d4f673bc873', 'e55d560e-55fa-47c3-a3ec-2aa0c319c2ef'
)
[IO.File]::WriteAllLines($providerFile, [string[]]($guids | ForEach-Object { "{$_} 0xffffffffffffffff 5" }), [Text.Encoding]::ASCII)

logman.exe create trace $session -ets -pf $providerFile -o $qcdx -f bincirc -max 64 -bs 64 -nb 16 64 -ft 1
if ($LASTEXITCODE -ne 0) { throw "Failed to start $session" }
try {
    logman.exe query $session -ets
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify the provider session' }
    wpr.exe -start GPU -filemode -recordtempto $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw 'Could not start WPR GPU' }
    try {
        "TRACE_START=$([DateTimeOffset]::Now.ToString('o'))"
        if ($Scenario -eq 'Nfsu') {
            try {
                $launch = @(& (Join-Path $PSScriptRoot 'start-nfsu.ps1'))
                $launch
            } catch { "NFSU_LAUNCH_ERROR=$($_.Exception.Message)" }
        } else {
            try { & (Join-Path $PSScriptRoot 'focus-probe.ps1') } catch { "FOCUS_PROBE_ERROR=$($_.Exception.Message)" }
        }
        "IDLE_START=$([DateTimeOffset]::Now.ToString('o'))"
        Start-Sleep -Seconds 60
        "TRACE_STOP_REQUEST=$([DateTimeOffset]::Now.ToString('o'))"
    } finally {
        wpr.exe -stop $gpu 'elish p2j baseline with GPU profile and companion miniport session'
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop WPR GPU' }
    }
} finally {
    logman.exe stop $session -ets
    if ($LASTEXITCODE -ne 0) { throw "Could not stop owned session $session" }
}

if ($Scenario -eq 'Nfsu') {
    $tag = $launch | Where-Object { $_ -match '^NFSU_TASK=elish-nfsu-live-[0-9a-f]{32}$' } | Select-Object -First 1
    if ($tag -and !(Get-Process -Name Speed -ErrorAction SilentlyContinue)) {
        Unregister-ScheduledTask -TaskName $tag.Substring(10) -Confirm:$false
        'NFSU_TEST_TASK_REMOVED'
    }
    Get-Process -Name Speed -ErrorAction SilentlyContinue | ForEach-Object { "NFSU_STILL_RUNNING PID=$($_.Id)" }
}

foreach ($path in $qcdx,$gpu) {
    $file = Get-Item -LiteralPath $path
    "ARTIFACT=$($file.Name) SHA256=$((Get-FileHash -LiteralPath $path).Hash) BYTES=$($file.Length)"
}
