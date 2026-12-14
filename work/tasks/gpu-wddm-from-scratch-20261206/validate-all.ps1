$ErrorActionPreference = 'Stop'

$task = $PSScriptRoot

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $task 'tests\run-tests.ps1')
if ($LASTEXITCODE -ne 0) {
    throw "portable tests failed: $LASTEXITCODE"
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $task 'build-offline.ps1')
if ($LASTEXITCODE -ne 0) {
    throw "offline package validation failed: $LASTEXITCODE"
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $task 'build-offline.ps1') -Architecture x64
if ($LASTEXITCODE -ne 0) {
    throw "AMD64 package validation failed: $LASTEXITCODE"
}

Write-Output 'validate-all: PASS (portable tests + ARM64 and AMD64 packages)'
