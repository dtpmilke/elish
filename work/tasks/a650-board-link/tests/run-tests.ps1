$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $PSScriptRoot 'test_a6xx_hw.exe'
$arm64Obj = Join-Path $PSScriptRoot 'a6xx_hw.arm64.obj'
$vsdev = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$hw = Join-Path $root 'src\a6xx_hw.c'
$test = Join-Path $PSScriptRoot 'test_a6xx_hw.c'
$pnp = Join-Path $root 'src\a6xx_pnp.c'
$pnpTest = Join-Path $PSScriptRoot 'test_pnp.c'
$pnpExe = Join-Path $PSScriptRoot 'test_pnp.exe'
$wddm = Join-Path $root 'src\wddm_dod.c'
$wddmObj = Join-Path $PSScriptRoot 'wddm_dod.arm64.obj'
$kit = 'C:\Program Files (x86)\Windows Kits\10'
$wdkInc = Join-Path $kit 'Include\10.0.26100.0\km'
$sharedInc = Join-Path $kit 'Include\10.0.26100.0\shared'
$umInc = Join-Path $kit 'Include\10.0.26100.0\um'

$hostCmd = 'call "{0}" -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX "{1}" "{2}" /Fe:"{3}"' -f $vsdev, $hw, $test, $out
& cmd.exe /d /s /c $hostCmd
if ($LASTEXITCODE -ne 0) { throw "x64 compile failed: $LASTEXITCODE" }

& $out
if ($LASTEXITCODE -ne 0) { throw "x64 tests failed: $LASTEXITCODE" }

$pnpCmd = 'call "{0}" -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX "{1}" "{2}" "{3}" /Fo:"{4}\\" /Fe:"{5}"' -f $vsdev, $hw, $pnp, $pnpTest, $PSScriptRoot, $pnpExe
& cmd.exe /d /s /c $pnpCmd
if ($LASTEXITCODE -ne 0) { throw "mock PnP compile failed: $LASTEXITCODE" }
& $pnpExe
if ($LASTEXITCODE -ne 0) { throw "mock PnP tests failed: $LASTEXITCODE" }

$dodTest = Join-Path $PSScriptRoot 'test_wddm_dod.c'
$dodExe = Join-Path $PSScriptRoot 'test_wddm_dod.exe'
$dodObj = Join-Path $PSScriptRoot 'test_wddm_dod.obj'
$dodCmd = 'call "{0}" -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX /D_AMD64_ /external:W0 /external:I"{1}" /external:I"{2}" /external:I"{3}" "{4}" /Fo:"{5}" /Fe:"{6}"' -f $vsdev, $wdkInc, $sharedInc, $umInc, $dodTest, $dodObj, $dodExe
& cmd.exe /d /s /c $dodCmd
if ($LASTEXITCODE -ne 0) { throw "display-only DDI mock compile failed: $LASTEXITCODE" }
& $dodExe
if ($LASTEXITCODE -ne 0) { throw "display-only DDI mock tests failed: $LASTEXITCODE" }

$renderTest = Join-Path $PSScriptRoot 'test_wddm_render.c'
$renderCore = Join-Path $root 'src\a650_render.c'
$renderEngine = Join-Path $root 'src\a650_engine.c'
$renderDma = Join-Path $root 'src\a650_windows_io.c'
$gmuParser = Join-Path $root 'src\a650_gmu_fw.c'
$hfi = Join-Path $root 'src\a650_hfi.c'
$gmuDomain = Join-Path $root 'src\a650_gmu_domain.c'
$gmuFixture = Join-Path $root '..\..\dev\d6-gpu\a650_gmu.bin'
$sqeFixture = Join-Path $root 'render-only-arm64\a650_sqe.fw'
if ((Get-FileHash -LiteralPath $gmuFixture).Hash -ne 'DF79FA8482FCC7587BB239B9C9E2B24BCE4729893B990FE3F82B30DA8175B01C') {
    throw 'The verified A650 GMU fixture hash does not match.'
}
if ((Get-FileHash -LiteralPath $sqeFixture).Hash -ne 'C863CEAC3A823AF215205D7803776BFDC68098C2C2A5D2FD05B4AA77CD336B4B') {
    throw 'The verified A650 SQE fixture hash does not match.'
}
$renderExe = Join-Path $PSScriptRoot 'test_wddm_render.exe'
$renderCmd = 'call "{0}" -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX /D_AMD64_ /external:W0 /external:I"{1}" /external:I"{2}" /external:I"{3}" "{4}" "{5}" "{6}" "{7}" "{8}" "{9}" "{10}" "{11}" /Fo:"{12}\\" /Fe:"{13}"' -f $vsdev, $wdkInc, $sharedInc, $umInc, $renderTest, $renderCore, $renderEngine, $hw, $renderDma, $gmuParser, $hfi, $gmuDomain, $PSScriptRoot, $renderExe
$extraSources = ' "' + (Join-Path $root 'src\ddr_owner.c') + '" "' + (Join-Path $root 'src\rpmh_boot.c') + '"'
$extraSources += ' "' + (Join-Path $root 'src\a650_board.c') + '"'
$extraSources += ' "' + (Join-Path $root 'src\a650_sqe_fw.c') + '"'
$renderCmd = $renderCmd.Replace(' /Fo:', $extraSources + ' /Fo:')
& cmd.exe /d /s /c $renderCmd
if ($LASTEXITCODE -ne 0) { throw "render-only DDI mock compile failed: $LASTEXITCODE" }
$capture = Join-Path $root '..\..\runs\fwt4b-post-20261118-hfi-qdata.bin'
if ((Get-FileHash -LiteralPath $capture).Hash -ne 'D24A45F3E86F78B2635FF6AB99C151C373FBC2143088B0D3E0DAA23A0802E6E6') {
    throw 'Unexpected FWT4B HFI fixture'
}
$boardReference = Join-Path $PSScriptRoot 'board-reference.bin'
if ((Get-FileHash $boardReference).Hash -ne '810173AE2234C646155E60CF513A96104A441F967EE3560BDEBA9D2CD6C0D17A') {
    throw 'Unexpected CMD DB / A003 test data'
}
$q118 = Join-Path $root '..\..\runs\fwt4b-post-20261118-hfi-q118.bin'
if ((Get-FileHash $q118).Hash -ne 'A6E71EC2627CC3A7ECE0A87437615F5EC78266945DF2471FDC6C96BFA8493309') {
    throw 'Unexpected FWT4B HFI headers'
}
& $renderExe $gmuFixture $sqeFixture $capture $boardReference $q118
if ($LASTEXITCODE -ne 0) { throw "render-only DDI mock tests failed: $LASTEXITCODE" }
$dualExe = Join-Path $PSScriptRoot 'test_wddm_dual.exe'
$dualCmd = $renderCmd.Replace($renderExe, $dualExe).Replace(' /std:c11', ' /std:c11 /DELISH_DUAL_HFI')
& cmd.exe /d /s /c $dualCmd
if ($LASTEXITCODE) { throw 'dual HFI compile failed' }
& $dualExe $gmuFixture $sqeFixture $capture $boardReference $q118
if ($LASTEXITCODE) { throw 'dual HFI mock failed' }

$armCmd = 'call "{0}" -arch=arm64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX /c "{1}" /Fo:"{2}"' -f $vsdev, $hw, $arm64Obj
& cmd.exe /d /s /c $armCmd
if ($LASTEXITCODE -ne 0) { throw "ARM64 compile failed: $LASTEXITCODE" }

$wddmCmd = 'call "{0}" -arch=arm64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX /wd5103 /D_ARM64_ /I"{1}" /I"{2}" /I"{3}" /c "{4}" /Fo:"{5}"' -f $vsdev, $wdkInc, $sharedInc, $umInc, $wddm, $wddmObj
& cmd.exe /d /s /c $wddmCmd
if ($LASTEXITCODE -ne 0) { throw "WDDM contract compile failed: $LASTEXITCODE" }

$renderDmaArmObj = Join-Path $PSScriptRoot 'a650_windows_io.arm64.obj'
$renderDmaArmCmd = 'call "{0}" -arch=arm64 -host_arch=x64 && cl.exe /nologo /std:c11 /kernel /W4 /WX /analyze /analyze:external- /D_ARM64_ /external:W0 /external:I"{1}" /external:I"{2}" /external:I"{3}" /c "{4}" /Fo:"{5}"' -f $vsdev, $wdkInc, $sharedInc, $umInc, $renderDma, $renderDmaArmObj
& cmd.exe /d /s /c $renderDmaArmCmd
if ($LASTEXITCODE -ne 0) { throw "ARM64 Windows resource contract compile failed: $LASTEXITCODE" }

& (Join-Path $root 'firmware\check.cmd')
if ($LASTEXITCODE -ne 0) { throw "firmware ownership tests failed: $LASTEXITCODE" }
$portExe = Join-Path $PSScriptRoot 'test_port.exe'
& clang -std=c11 -Wall -Wextra -Werror -Wno-unused-parameter -I (Join-Path $root 'src') (Join-Path $PSScriptRoot 'test_port.c') $renderEngine $renderCore $gmuParser $hw -o $portExe
if ($LASTEXITCODE -ne 0) { throw "port validation build failed: $LASTEXITCODE" }
& $portExe $gmuFixture
if ($LASTEXITCODE -ne 0) { throw "port validation tests failed: $LASTEXITCODE" }
Write-Output 'offline-test: PASS (x64 run + ARM64 core + WDDM contract compile + firmware + port)'
