$ErrorActionPreference = 'Stop'
$testRoot = Join-Path ([IO.Path]::GetTempPath()) ('r13-series-' + [guid]::NewGuid().ToString('N'))
New-Item -Type Directory $testRoot | Out-Null
$exe = Join-Path $testRoot 'frame-series-x64.exe'
& "$PSScriptRoot/build.ps1" -Arch x64 -OutFile $exe | Out-Null
if (!(Test-Path -LiteralPath $exe)) {throw 'x64 build missing'}
$cases = @(
    @{Name='--self-test'; Reason='deadline'; Code=2},
    @{Name='--self-test-api'; Reason='api_status'; Code=2},
    @{Name='--self-test-ok'; Reason=$null; Code=0}
)
foreach ($case in $cases) {
    $dir = Join-Path $testRoot $case.Name
    New-Item -Type Directory $dir | Out-Null
    $lines = & $exe $dir $case.Name
    if ($LASTEXITCODE -ne $case.Code) {throw "Unexpected exit $LASTEXITCODE for $($case.Name)"}
    $marker = Join-Path $dir 'first-gap.txt'
    if ($case.Reason) {
        $record = (Get-Content -LiteralPath $marker -Raw).Trim()
        if ($record -cne $lines -or $record -notlike "reason=$($case.Reason) stage=present frame=2 target=18 last_shown=17 *") {
            throw "Unexpected marker $record"
        }
        $values = ConvertFrom-StringData ($record -replace ' ',"`n")
        $elapsed = ([long]$values.detected_qpc - [long]$values.start_qpc) * 1000 / [long]$values.qpc_frequency
        if ($case.Reason -eq 'deadline' -and $elapsed -lt [int]$values.threshold_ms) {throw 'Premature marker'}
        if ($case.Reason -eq 'api_status' -and $values.hr_u32 -ne '2289696773') {throw 'Wrong HRESULT'}
    } elseif (Test-Path -LiteralPath $marker) {throw 'False trigger after completing last frame'}
    if (Test-Path -LiteralPath (Join-Path $dir '.first-gap.tmp')) {throw 'Temporary marker left behind'}
    "PASS $($case.Name)"
    & $exe $dir $case.Name | Out-Null
    if ($LASTEXITCODE -ne 1) {throw 'Existing output directory was reused'}
    if ($case.Reason -and (Get-Content -LiteralPath $marker -Raw).Trim() -cne $record) {
        throw 'Existing first-gap marker was overwritten'
    }
}
$headers = & llvm-readobj --file-headers "$PSScriptRoot/frame-series-arm64.exe"
if ($LASTEXITCODE -ne 0 -or !($headers -match 'Machine: IMAGE_FILE_MACHINE_ARM64 ')) {throw 'Packaged binary machine mismatch'}
"PASS ARM64 PE and output-directory reuse checks"
$run = '1234567890abcdef1234567890abcdef'
foreach ($invalid in @('x', $run.ToUpperInvariant(), ($run + '0'))) {
    & $exe --resume-etw $invalid
    if ($LASTEXITCODE -ne 1) {throw 'Accepted malformed resume run id'}
}
& $exe --resume-etw $run
if ($LASTEXITCODE -ne 5) {throw 'Expected no enabled resume consumer'}
"PASS resume marker validation and unavailable consumer"

$etwExe = Join-Path $testRoot 'frame-etw-test.exe'
& "$PSScriptRoot/build.ps1" -Arch x64 -OutFile $etwExe -PrivateEtwTest | Out-Null
foreach ($mode in @('deadline','resume')) {
    $dir = New-Item -Type Directory (Join-Path $testRoot "etw-$mode")
    Push-Location $dir.FullName
    try {
        if ($mode -eq 'deadline') {
            & $etwExe $dir.FullName --self-test | Out-Null
            if ($LASTEXITCODE -ne 2) {throw "Private ETW test returned $LASTEXITCODE"}
            $want = (Get-Content -LiteralPath 'first-gap.txt' -Raw).Trim()
        } else {
            & $etwExe --resume-etw $run
            if ($LASTEXITCODE -ne 0) {throw "Private resume test returned $LASTEXITCODE"}
            if ((Test-Path -LiteralPath 'series.log') -or (Test-Path -LiteralPath 'first-gap.txt')) {
                throw 'Resume unexpectedly created probe output'
            }
            $want = "kd_resumed run=$run"
        }
        $bytes = [IO.File]::ReadAllBytes((Resolve-Path 'decoded-utf16.bin').Path)
        $decoded = [Text.Encoding]::Unicode.GetString($bytes).TrimEnd([char]0)
        if ($decoded -cne $want) {throw "Private ETL payload mismatch for $mode"}
        $etls = @(Get-ChildItem -File -Filter 'gap*')
        if ($etls.Count -ne 1) {throw "Expected one private trace, found $($etls.Name)"}
        Copy-Item -LiteralPath $etls[0].FullName -Destination 'private-trace.etl'
        & python "$PSScriptRoot/../queue_tail.py" (Resolve-Path 'private-trace.etl').Path --out 'queue.json'
        if ($LASTEXITCODE) {throw "Queue analyzer failed for $mode"}
        $events = @((Get-Content 'queue.json' -Raw | ConvertFrom-Json).marker_events)
        if ($events.Count -ne 1 -or $events[0].payload -cne $want) {
            throw "Queue analyzer did not recover exact $mode marker from ETL"
        }
    } finally {Pop-Location}
    "PASS $mode ETL payload and provider descriptor"
}
