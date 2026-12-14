$ErrorActionPreference = 'Stop'
$nativeRoot = $PSScriptRoot
$compiler = 'C:/msys64/ucrt64/bin/g++.exe'
$env:PATH = 'C:/msys64/ucrt64/bin;' + $env:PATH
$outputRoot = Join-Path $nativeRoot "page-aware"
New-Item -ItemType Directory -Path $outputRoot -Force | Out-Null
Push-Location -LiteralPath $outputRoot
try {
    & $compiler -std=c++17 -Wall -Wextra -Werror -O2 -static -shared (Join-Path $nativeRoot bridge.cpp) -o hfi_bridge.dll '-Wl,--no-insert-timestamp' '-Wl,--dynamicbase' '-Wl,--nxcompat' -luuid
    if ($LASTEXITCODE -ne 0) { throw 'DLL build failed' }
    foreach ($testSource in @('test_core', 'probe_callbacks', 'probe_entrypoint')) {
        & $compiler -std=c++17 -Wall -Wextra -Werror -Wno-cast-function-type -O2 -static (Join-Path $nativeRoot "$testSource.cpp") -o "$testSource.exe" -luuid
        if ($LASTEXITCODE -ne 0) { throw "Build failed: $testSource" }
    }
    & ./test_core.exe | Tee-Object -FilePath core-results.txt
    if ($LASTEXITCODE -ne 0) { throw 'Native core tests failed' }
    $engineEvidence = [IO.Path]::GetFullPath((Join-Path $nativeRoot '../../hfi-breakpoint-local/engine-evidence'))
    $inventedDump = Join-Path $engineEvidence 'synthetic-arm64.dmp'
    & ./probe_callbacks.exe $engineEvidence $inventedDump | Tee-Object -FilePath callback-results.txt
    if ($LASTEXITCODE -ne 0) { throw 'Private callback test failed' }
    & ./probe_entrypoint.exe $engineEvidence $inventedDump (Join-Path $outputRoot 'hfi_bridge.dll') | Tee-Object -FilePath entrypoint-results.txt
    if ($LASTEXITCODE -ne 0) { throw 'DLL entrypoint refusal test failed' }
    Get-FileHash -LiteralPath (Join-Path $outputRoot 'hfi_bridge.dll') -Algorithm SHA256
} finally { Pop-Location }

