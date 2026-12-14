# Run in the ARM64 cross tools environment, with Windows Kits installed.
# No firmware, signing, device, or driver-store access.
param([string]$Kit = 'C:\Program Files (x86)\Windows Kits\10',
      [string]$Version = '10.0.26100.0')
$ErrorActionPreference = 'Stop'
if ($env:VSCMD_ARG_TGT_ARCH -ne 'arm64') { throw 'Run VsDevCmd.bat -arch=arm64 -host_arch=x64 first' }
$src = Join-Path (Split-Path $PSScriptRoot -Parent) 'src'
$inc = Join-Path $Kit "Include\$Version"
$out = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
[void][IO.Directory]::CreateDirectory($out)
Push-Location $out
try {
    $objects = foreach ($unit in 'elish_board_provider','ddr_owner','rpmh_boot','a650_smmu','elish_gmu_pt','elish_native_power','elish_apss_wdk') {
        & cl.exe /nologo /std:c11 /c /kernel /GS /O2 /Zl /W4 /WX /external:W0 /D_ARM64_ `
            "/external:I$inc\km" "/external:I$inc\shared" "/external:I$inc\um" `
            "$src\$unit.c" "/Fo$unit.obj" | Out-Host
        if ($LASTEXITCODE) { throw "Compilation failed for $unit" }
        "$unit.obj"
    }
    & lib.exe /nologo /machine:arm64 /out:provider.lib @objects
    if ($LASTEXITCODE) { throw 'Library creation failed' }
    $symbols = & dumpbin.exe /linkermember:1 provider.lib
    if ($LASTEXITCODE) { throw 'Symbol check failed' }
    foreach ($name in 'ElishProviderInit','ElishProviderPnp','elish_ddr_service_init','ElishResolveMmu1V1','ElishFetchBoardGrant','ElishNativePnp','ElishNativeOpenLocked','ElishNativeCloseLocked') {
        if (!($symbols -match "\b$name\b")) { throw "Missing $name" }
    }
    'PASS ARM64 provider library (offline only)'
} finally {
    Pop-Location
    Remove-Item -LiteralPath $out -Recurse -Force
}
