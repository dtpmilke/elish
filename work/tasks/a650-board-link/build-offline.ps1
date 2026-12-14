param(
    [ValidateSet('arm64', 'x64')][string]$Architecture = 'arm64',
    [ValidateSet('none', 'baseline', 'lifecycle', 'poststart', 'caps')][string]$QemuMode = 'none',
    [switch]$AcpiGpu0,
    [switch]$RenderOnly,
    [switch]$DualHfi
)

$ErrorActionPreference = 'Stop'
if ($DualHfi -and !$RenderOnly) { throw 'DualHfi requires RenderOnly' }

$task = $PSScriptRoot
$kit = 'C:\Program Files (x86)\Windows Kits\10'
$version = '10.0.26100.0'
$vsdev = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$name, $packageDir, $machine, $machineId, $archDefine, $targetOs = if ($Architecture -eq 'arm64') {
    'ElishA6xx', 'display-only-arm64\package', 'ARM64', 0xAA64, '_ARM64_', '10_GE_ARM64'
} else {
    'ElishA6xxVm', 'package-vm', 'X64', 0x8664, '_AMD64_', '10_GE_X64'
}
$isDod = $Architecture -eq 'arm64'
$out = if ($isDod) { Join-Path $task 'display-only-arm64\out' } else { Join-Path $task "out\$Architecture" }
$package = Join-Path $task $packageDir
if ($AcpiGpu0) {
    if (-not $isDod -or $QemuMode -ne 'none') { throw 'ACPI GPU0 requires the native ARM64 build.' }
    $name = 'ElishA650Gpu0'
    $slice = Join-Path $task 'display-only-arm64\acpi-gpu0'
    $out = Join-Path $slice 'out'
    $package = Join-Path $slice 'package'
}
if ($RenderOnly) {
    if (-not $isDod -or $AcpiGpu0 -or $QemuMode -ne 'none') {
        throw 'Render-only requires the separate synthetic ARM64 package.'
    }
    $name = 'ElishA650Render'
    $slice = Join-Path $task 'render-only-arm64'
    $out = Join-Path $slice 'out'
    $package = Join-Path $slice 'package'
}
if ($QemuMode -ne 'none') {
    if ($Architecture -ne 'x64') { throw 'QEMU package requires AMD64.' }
    $out = Join-Path $task "out\qemu-$QemuMode"
    $package = Join-Path $task "vm-smoke\qemu\package-$QemuMode"
}
$hasLifecycle = $QemuMode -in @('lifecycle', 'poststart', 'caps')
$extraDefines = if ($QemuMode -eq 'caps') { '/DELISH_QEMU_PCI_LIFECYCLE /DELISH_QEMU_REPORT_CAPS' } elseif ($hasLifecycle) { '/DELISH_QEMU_PCI_LIFECYCLE' } else { '' }
if ($AcpiGpu0) { $extraDefines = '/DELISH_LOG_POST_HANDOFF' }
if ($DualHfi) { $extraDefines += ' /DELISH_DUAL_HFI' }
$sys = Join-Path $out "$name.unsigned.sys"
$map = Join-Path $out "$name.map"
$packageSys = Join-Path $package "$name.sys"
$incKm = Join-Path $kit "Include\$version\km"
$incShared = Join-Path $kit "Include\$version\shared"
$incUm = Join-Path $kit "Include\$version\um"
$libs = Join-Path $kit "Lib\$version\km\$Architecture"
$infverif = Join-Path $kit "Tools\$version\x64\InfVerif.exe"
$inf2cat = Join-Path $kit "bin\$version\x86\Inf2Cat.exe"
$apiValidator = Join-Path $kit "bin\$version\x64\ApiValidator.exe"
$universalApis = Join-Path $kit "build\$version\universalDDIs\$Architecture\UniversalDDIs.xml"
$inf = Join-Path $package "$name.inf"

foreach ($dir in @($out, $package)) {
    New-Item -ItemType Directory -Force $dir | Out-Null
}
if ($QemuMode -ne 'none') {
    $versionNumber = switch ($QemuMode) {
        'baseline' { '0.4.1.0' }
        'lifecycle' { '0.5.0.0' }
        'poststart' { '0.5.1.0' }
        'caps' { '0.5.2.0' }
    }
    $sourceInf = Get-Content -LiteralPath (Join-Path $task 'vm-smoke\qemu\package\ElishA6xxVm.inf') -Raw
    if ($sourceInf -notmatch '0\.4\.0\.0' -or $sourceInf -notmatch 'PCI\\VEN_1AF4&DEV_1050') {
        throw 'Unexpected QEMU base INF.'
    }
    Set-Content -LiteralPath $inf -Encoding Ascii -Value ($sourceInf.Replace('0.4.0.0', $versionNumber))
}

$units = if ($RenderOnly) {
    Copy-Item -LiteralPath (Join-Path $slice 'ElishA650Render.inf') -Destination $inf -Force
    $firmware = Join-Path $task '..\..\dev\d6-gpu\a650_gmu.bin'
    if ((Get-FileHash -LiteralPath $firmware).Hash -ne 'DF79FA8482FCC7587BB239B9C9E2B24BCE4729893B990FE3F82B30DA8175B01C') {
        throw 'A650 GMU firmware differs from the linux-firmware 20260221 image.'
    }
    Copy-Item -LiteralPath $firmware -Destination $package -Force
    $sqe = Join-Path $slice 'a650_sqe.fw'
    if ((Get-FileHash -LiteralPath $sqe).Hash -ne 'C863CEAC3A823AF215205D7803776BFDC68098C2C2A5D2FD05B4AA77CD336B4B') {
        throw 'A650 SQE firmware differs from the linux-firmware 20260221 image.'
    }
    Copy-Item -LiteralPath $sqe -Destination $package -Force
    foreach ($notice in @('LICENSE.qcom', 'NOTICE.txt')) {
        Copy-Item -LiteralPath (Join-Path $slice $notice) -Destination $package -Force
    }
    @('wddm_render', 'a650_render_platform', 'a650_resource', 'a650_driver_firmware', 'a650_windows_io', 'a650_board', 'a650_sqe_fw', 'elish_gmu_wdk_map', 'ddr_owner', 'rpmh_boot', 'a650_smmu', 'a650_engine', 'a650_gmu_fw', 'a650_gmu_domain', 'a650_hfi', 'a650_render', 'a6xx_hw')
} elseif ($isDod) {
    $sourceInfPath = if ($AcpiGpu0) {
        Join-Path $slice 'ElishA650Gpu0.inf'
    } else {
        Join-Path $task 'display-only-arm64\ElishA6xx.inf'
    }
    Copy-Item -LiteralPath $sourceInfPath -Destination $inf -Force
    @('wddm_dod', 'a650_display', 'a650_vidpn')
} else {
    @('wddm_kmd', 'a6xx_hw', 'a6xx_pnp')
}
$compileUnits = @($units)
if ($RenderOnly) {
    $lower = @('a650_runtime_publisher','elish_apss_wdk','elish_platform_owner','elish_board_source','elish_mmu1_board','elish_gmu_pt','elish_board_provider','elish_native_power')
    $compileUnits += $lower
    $compileUnits += @('elish_gpu0','elish_gpu0_filter')
    $lower += @('elish_gmu_wdk_map','a650_gmu_domain','ddr_owner','rpmh_boot','a650_smmu')
    $members = ($lower | ForEach-Object { '"{0}"' -f (Join-Path $out "$_.obj") }) -join ' '
    $providerLib = Join-Path $out 'ElishPlatformOwner.lib'
}
$compile = foreach ($unit in $compileUnits) {
    $source = Join-Path $task "src\$unit.c"
    $object = Join-Path $out "$unit.obj"
    $response = Join-Path $out "$unit.cl.rsp"
    $options = '/nologo /std:c11 /c /kernel /GS /O2 /Zl /W4 /WX /analyze /analyze:external- /external:W0 /D{0} /external:I"{1}" /external:I"{2}" /external:I"{3}" "{4}" /Fo:"{5}" {6}' -f $archDefine, $incKm, $incShared, $incUm, $source, $object, $extraDefines
    [IO.File]::WriteAllText($response, $options, [Text.Encoding]::Unicode)
    'cl.exe @"{0}"' -f $response
}
$objects = ($units | ForEach-Object { '"{0}"' -f (Join-Path $out "$_.obj") }) -join ' '
$link = 'link.exe /nologo /DRIVER /SUBSYSTEM:NATIVE,10.0 /ENTRY:GsDriverEntry /MACHINE:{0} /NODEFAULTLIB /RELEASE /OPT:REF /MAP:"{1}" /OUT:"{2}" {3} "{4}\ntoskrnl.lib" "{4}\hal.lib" "{4}\displib.lib" "{4}\bufferoverflowfastfailk.lib" "{4}\libcntpr.lib"' -f $machine, $map, $sys, $objects, $libs
$cmd = @(
    ('call "{0}" -arch={1} -host_arch=x64' -f $vsdev, $Architecture)
    $compile
    if ($RenderOnly) { 'lib.exe /nologo /machine:arm64 /out:"{0}" {1}' -f $providerLib, $members }
    $link
    if ($RenderOnly) {
        $filterSys = Join-Path $out 'ElishGpu0Lower.sys'
        $filterMap = Join-Path $out 'ElishGpu0Lower.map'
        $filterObjects = ($compileUnits | Where-Object {$_ -ne 'wddm_render'} | ForEach-Object { '"{0}"' -f (Join-Path $out "$_.obj") }) -join ' '
        $filterRsp = Join-Path $out 'lower.link.rsp'
        $filterLink = $link.Replace($objects,$filterObjects).Replace($sys,$filterSys).Replace($map,$filterMap)
        [IO.File]::WriteAllText($filterRsp,$filterLink.Substring('link.exe '.Length),[Text.Encoding]::Unicode)
        'link.exe @"{0}"' -f $filterRsp
    }
    ('link.exe /dump /imports "{0}"' -f $sys)
) -join ' && '
& cmd.exe /d /s /c $cmd
if ($LASTEXITCODE -ne 0) {
    throw "$Architecture driver build/link failed: $LASTEXITCODE"
}

$peBytes = [IO.File]::ReadAllBytes($sys)
$pe = [BitConverter]::ToInt32($peBytes, 0x3c)
if ([BitConverter]::ToUInt32($peBytes, $pe) -ne 0x4550 -or
    [BitConverter]::ToUInt16($peBytes, $pe + 4) -ne $machineId -or
    [BitConverter]::ToUInt16($peBytes, $pe + 24) -ne 0x20b -or
    [BitConverter]::ToUInt32($peBytes, $pe + 40) -eq 0 -or
    [BitConverter]::ToUInt16($peBytes, $pe + 92) -ne 1) {
    throw "Unexpected $Architecture PE headers"
}
$linkedSymbols = Get-Content -LiteralPath $map -Raw
$requiredSymbols = @('GsDriverEntry')
if ($RenderOnly) {
    $requiredSymbols += @('DxgkInitialize', 'ElishOpenRenderPlatform', 'a650_engine_open_guarded', 'ElishRuntimeControl', 'ElishAcquireA650Port', 'ElishGetA650RegisterOps', 'ElishGetA650DmaOps', 'a650_render_map', 'a650_render_submit', 'a650_render_poll')
    $requiredSymbols += @('ElishAcquireDriverFirmware', 'ElishReleaseDriverFirmware', 'ElishFindA650GfxInterruptCandidate')
    # /O2 may inline validate_port into engine_open. Test that function directly in run-tests.ps1.
    $requiredSymbols += @('ElishRenderQuery', 'a650_gmu_fw_plan', '__imp_IoGetDriverDirectory', '__imp_ZwOpenFile',
                          '__imp_ZwReadFile', 'UploadGmuFirmware', 'a650_gmu_fw_upload')
    $requiredSymbols += @('ElishInitHfiQueues', 'ElishWriteHfiCommand', 'ElishReadHfiResponse')
    $requiredSymbols += @('ElishValidateSqeFirmware', 'StageSqe', 'ElishProbeGpuSmmuInterface', '__imp_IoGetDeviceInterfaces')
    $requiredSymbols += @('ElishPrepareGmuDomain', 'ElishReleaseGmuDomain')
    $requiredSymbols += @('ElishResolveBoardPort', 'ElishRetireGmuWdkMap')
    $requiredSymbols += @('ElishQueryRuntime', 'ElishReleaseRuntime')
    $requiredSymbols += @('ElishBoardStart', 'ElishBoardStop', 'ElishBindGmuWdkMap',
                          'ElishStartGpuMemory', 'ElishStopGpuMemory', 'elish_ddr_claim_gpu_locked',
                          'elish_ddr_gpu_locked', 'elish_ddr_confirm_locked', 'elish_ddr_release_gpu_locked', 'elish_ddr_owner_poll_locked',
                          'elish_rpmh_ddr_start', '__imp_MmAllocatePagesForMdlEx')
    $requiredSymbols += @('__imp_IoGetDevicePropertyData')
    $providerSymbols = & llvm-nm --defined-only --extern-only $providerLib
    foreach ($entry in 'ElishBoardPnpLocked','ElishBoardDrainLocked','ElishInitMmu1Power','ElishRetireMmu1Power','ElishInitMmu1BoardLocked','ElishRetireMmu1BoardLocked','ElishInitPtBoardLocked','ElishRetirePtBoardLocked') {
        if (!($providerSymbols -match "\sT $entry$")) { throw "Missing MMU1 vote symbol $entry" }
    }
    "PASS: opt-in MMU1 vote adapter in ARM64 platform library"
    if ($LASTEXITCODE) { throw 'Provider library inspection failed' }
    foreach ($entry in 'ElishConnectPlatformLocked','ElishInitPlatform','ElishInitMappedPlatform','ElishInitServicePlatform','ElishInitHalServicePlatform','elish_ddr_open_locked','elish_ddr_close_locked','ElishDrainPlatform','ElishInitApssWdk','ElishRetireApssWdk',
                        'ElishAnswerRuntime','ElishWithdrawRuntime','ElishBindGmuWdkMap','ElishBindGmuAcpi','elish_ddr_owner_set_locked','ElishCompleteApssDdr',
                        'ElishCaptureApssLocked','ElishReleaseApssNotice') {
        if (!($providerSymbols -match "\sT $entry$")) { throw "Missing provider symbol $entry" }
    }
    foreach ($entry in 'ElishProviderInit','ElishProviderPnp','ElishNativePnp','ElishNativeOpenLocked','ElishNativePeersLocked','ElishNativeCloseLocked','ElishInitBoardSourceLocked','ElishInitServiceBoardLocked','ElishAnswerBoardGrant','ElishRetireBoardSourceLocked','elish_rpmh_cfg_start','elish_rpmh_cfg_poll','ElishInitConfigApss','ElishDropConfigApss') {
        if (!($providerSymbols -match "\sT $entry$")) { throw "Missing board provider symbol $entry" }
    }
    "PASS: ARM64 board grant publisher and SN11/CN0 transport in platform library"
    "PASS: lower ARM64 library symbols SHA256=$((Get-FileHash $providerLib).Hash)"
    $filterSymbols = Get-Content $filterMap -Raw
    foreach ($entry in 'ElishArmLastRelease','ElishProbeMmu1V1','ElishResolveMmu1V1','__imp_IoGetDeviceObjectPointer','__imp_IoGetIommuInterfaceEx') {
        if ($filterSymbols -notmatch "\s$entry\s") {throw "Lower driver missing $entry"}
    }
    foreach ($symbol in 'DriverEntry','ElishGpu0Start','ElishGpu0Query','ElishGpu0Drain','ElishConnectPlatformLocked','ElishAnswerRuntime','ElishGpu0MatchResources','__imp_IoAttachDeviceToDeviceStackSafe') {
        if ($filterSymbols -notmatch "\s$symbol\s") { throw "Lower driver missing $symbol" }
    }
    if ($filterSymbols -match 'DxgkInitialize|wddm_render.obj') { throw 'Unexpected miniport entry in lower driver' }
    "PASS: GPU0 lower ARM64 SYS linked separately SHA256=$((Get-FileHash $filterSys).Hash)"
    if ($linkedSymbols -match '(?m)^\s*[0-9a-f]+:[0-9a-f]+\s+DxgkInitializeDisplayOnlyDriver\s+') {
        throw 'Render-only image links the display-only initializer.'
    }
} elseif ($isDod) {
    $requiredSymbols += @('ElishOpenA650Display', 'ElishDodCommit', 'DxgkInitializeDisplayOnlyDriver')
    if ($AcpiGpu0) { $requiredSymbols += 'ElishTracePostHandoff' }
    if ($linkedSymbols -match '(?m)^\s*[0-9a-f]+:[0-9a-f]+\s+(DxgkInitialize|a6xx_device_init)\s+') {
        throw 'A650 display-only image links a full miniport or 3D initialization entry.'
    }
} else {
    $requiredSymbols += @('a6xx_profile_for_gpu', 'elish_add', 'elish_stop')
    if ($hasLifecycle) {
        if ($linkedSymbols -match '(?m)^\s*[0-9a-f]+:[0-9a-f]+\s+a6xx_device_init\s+') {
            throw 'QEMU lifecycle package unexpectedly links the A650 initialization path.'
        }
    } else {
        $requiredSymbols += @('a6xx_device_init', 'elish_start')
    }
}
foreach ($symbol in $requiredSymbols) {
    if ($linkedSymbols -notmatch "(?m)^\s*[0-9a-f]+:[0-9a-f]+\s+$symbol\s+") {
        throw "Missing $symbol from $Architecture link map"
    }
}

Copy-Item -LiteralPath $sys -Destination $packageSys -Force

& $infverif /w $inf
if ($LASTEXITCODE -ne 0) {
    throw "InfVerif /w failed: $LASTEXITCODE"
}

& $infverif /h $inf
if ($LASTEXITCODE -ne 0) {
    throw "InfVerif /h failed: $LASTEXITCODE"
}

& $inf2cat /driver:$package /os:$targetOs /uselocaltime /nocat
if ($LASTEXITCODE -ne 0) {
    throw "Inf2Cat /nocat failed: $LASTEXITCODE"
}

& $inf2cat /driver:$package /os:$targetOs /uselocaltime /verbose
if ($LASTEXITCODE -ne 0) {
    throw "Inf2Cat failed: $LASTEXITCODE"
}

if ($RenderOnly) {
    & $apiValidator "-BinaryPath:$filterSys" "-SupportedApiXmlFiles:$universalApis" -StrictCompliance:true
    if ($LASTEXITCODE) { throw "Lower ApiValidator failed: $LASTEXITCODE" }
    "PASS: GPU0 lower ApiValidator"
}
& $apiValidator "-BinaryPath:$packageSys" "-SupportedApiXmlFiles:$universalApis" -StrictCompliance:true
if ($LASTEXITCODE -ne 0) {
    throw "ApiValidator failed: $LASTEXITCODE"
}

$hashes = Get-FileHash -Algorithm SHA256 $sys, $packageSys, (Join-Path $package "$name.cat")
if ($hashes[0].Hash -ne $hashes[1].Hash) { throw 'Package image mismatch' }
$hashes | Format-List Path, Hash

Write-Output "offline-package $($Architecture): PASS (.sys + /analyze + InfVerif + Inf2Cat + ApiValidator)"

