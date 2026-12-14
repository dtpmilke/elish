<#
.SYNOPSIS
    Deploys elishpep.sys (native Windows Processor PEP driver for Xiaomi Pad 5 Pro / elish)
    to the tablet over SSH/SCP.

.DESCRIPTION
    Boot-start PEP drivers whose DriverEntry calls PoFxRegisterPluginEx work cleanly as a
    Start=0 kernel service (Type=1, Group="Core Platform Extensions",
    ImagePath=\SystemRoot\System32\drivers\elishpep.sys) even without a Root PnP devnode.
    The kernel loads boot-start drivers in "Core Platform Extensions" before PPM initialization,
    allowing DriverEntry to register the PEP plugin and create \Device\ElishPep directly.

    This script:
      1. Verifies the local signed driver binary exists and has an Authenticode signature.
      2. Copies elishpep.sys, elishpep.inf, and (if present) elishpep-cli.exe to
         C:\elish\pkg\elishpep\ on the tablet.
      3. Backs up qcpep, elishtsens, elishepss (and existing elishpep) registry keys to
         C:\elish\pkg\backup-elishpep\ on the tablet.
      4. Aborts if qcpep EnableProcessorManagement != 0 (BSOD 0x7E hazard) or if
         elishepss Start != 4 (two-writer hazard).
      5. Sets elishtsens ThermCtl = 0 when -RegisterAsPep 1 (so elishtsens stays read-only).
      6. Copies elishpep.sys to C:\Windows\System32\drivers\elishpep.sys and registers/updates
         the elishpep boot-start service and Parameters registry values via sc.exe / reg.exe.
      7. Does NOT reboot unless -Reboot is explicitly specified.

.EXAMPLE
    # Safe dry-run first boot (driver loads, exposes \\.\ElishPep, does not register as PEP):
    .\deploy_elishpep.ps1 -RegisterAsPep 0

.EXAMPLE
    # Full PEP deployment:
    .\deploy_elishpep.ps1 -RegisterAsPep 1
#>
[CmdletBinding()]
param(
    [string]$SignedSys = 'C:\elish-pc\work\dev\elishpep\out\elishpep.signed.sys',
    [string]$Inf       = 'C:\elish-pc\work\dev\elishpep\src\elishpep.inf',
    [string]$CliExe    = 'C:\elish-pc\work\dev\elishpep\out\elishpep-cli.exe',
    [ValidateSet(0, 1)]
    [int]$RegisterAsPep = 1,
    [string]$HostAddr     = 'user@192.0.2.1',
    [string]$IdentityFile = 'C:\elish-pc\secrets\elish_ed25519',
    [switch]$Reboot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$sshOpts = @('-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=NUL')
if (-not [string]::IsNullOrWhiteSpace($IdentityFile) -and (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
    $sshOpts = @('-i', $IdentityFile) + $sshOpts
}

function Invoke-RemotePowerShell {
    param(
        [Parameter(Mandatory)][string]$Target,
        [Parameter(Mandatory)][string]$ScriptText
    )
    $ScriptText | & ssh @sshOpts $Target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command -"
    if ($LASTEXITCODE -ne 0) {
        throw "Remote PowerShell command failed on $Target (exit code $LASTEXITCODE)."
    }
}

Write-Host "=== [1/5] Verifying local artifacts ===" -ForegroundColor Cyan

if (-not (Test-Path -LiteralPath $SignedSys -PathType Leaf)) {
    throw "Signed driver not found: $SignedSys"
}
if (-not (Test-Path -LiteralPath $Inf -PathType Leaf)) {
    throw "INF file not found: $Inf"
}

$sig = Get-AuthenticodeSignature -FilePath $SignedSys
if ($null -eq $sig -or $null -eq $sig.SignerCertificate -or
    $sig.Status -eq 'NotSigned' -or $sig.Status -eq 'HashMismatch' -or
    $sig.Status -eq 'NotSupportedFileFormat') {
    throw "Authenticode signature check failed for ${SignedSys}: Status=$($sig.Status)"
}

$localSha1 = (Get-FileHash -LiteralPath $SignedSys -Algorithm SHA1).Hash
Write-Host ("  SignedSys : {0}" -f $SignedSys)
Write-Host ("  SHA1      : {0}" -f $localSha1)
Write-Host ("  Signature : Status={0}, Subject={1}, Thumbprint={2}" -f $sig.Status, $sig.SignerCertificate.Subject, $sig.SignerCertificate.Thumbprint)
if ($sig.Status -ne 'Valid') {
    Write-Warning "Local trust status is '$($sig.Status)' (expected for test-signed cert if not installed in host Trusted Root; proceeding because SignerCertificate is present and hash is intact)."
}

$hasCli = Test-Path -LiteralPath $CliExe -PathType Leaf
if ($hasCli) {
    Write-Host ("  CliExe    : {0}" -f $CliExe)
} else {
    Write-Warning "CLI executable not found at $CliExe (skipping CLI copy)."
}
Write-Host ("  Inf       : {0}" -f $Inf)
Write-Host ("  Target    : {0} (RegisterAsPep={1})" -f $HostAddr, $RegisterAsPep)

Write-Host "`n=== [2/5] Preparing remote directories on $HostAddr ===" -ForegroundColor Cyan
$prepScript = @'
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path 'C:\elish\pkg\elishpep' | Out-Null
New-Item -ItemType Directory -Force -Path 'C:\elish\pkg\backup-elishpep' | Out-Null
Write-Host "Remote directories ready."
'@
Invoke-RemotePowerShell -Target $HostAddr -ScriptText $prepScript

Write-Host "`n=== [3/5] Copying files to C:\elish\pkg\elishpep\ ===" -ForegroundColor Cyan
& scp @sshOpts $SignedSys "${HostAddr}:C:/elish/pkg/elishpep/elishpep.sys"
if ($LASTEXITCODE -ne 0) { throw "scp failed for $SignedSys" }

& scp @sshOpts $Inf "${HostAddr}:C:/elish/pkg/elishpep/elishpep.inf"
if ($LASTEXITCODE -ne 0) { throw "scp failed for $Inf" }

if ($hasCli) {
    & scp @sshOpts $CliExe "${HostAddr}:C:/elish/pkg/elishpep/elishpep-cli.exe"
    if ($LASTEXITCODE -ne 0) { throw "scp failed for $CliExe" }
}

Write-Host "`n=== [4/5] Backing up registry, verifying safety preconditions, and installing service ===" -ForegroundColor Cyan
$remoteDeployTemplate = @'
$ErrorActionPreference = 'Stop'
$expectedSha1  = '__EXPECTED_SHA1__'
$registerAsPep = __REGISTER_AS_PEP__

$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = 'C:\elish\pkg\backup-elishpep'

# 1. Back up current qcpep, elishtsens, elishepss (and existing elishpep) registry keys
foreach ($svc in @('qcpep', 'elishtsens', 'elishepss', 'elishpep')) {
    $regPath = "HKLM\SYSTEM\CurrentControlSet\Services\$svc"
    if (Test-Path "Registry::$regPath") {
        $outFile = Join-Path $backupDir ("{0}-{1}.reg" -f $svc, $ts)
        & reg.exe export $regPath $outFile /y | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to export $regPath to $outFile"
        }
        Write-Host "Backed up $regPath -> $outFile"
    } else {
        Write-Host "Skip backup (not present): $regPath"
    }
}

# 2. Verify qcpep EnableProcessorManagement == 0 (NEVER allow 1 -> BSOD 0x7E)
$qcpepParams = 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters'
if (-not (Test-Path $qcpepParams)) {
    throw "ABORT: $qcpepParams not found; cannot verify qcpep EnableProcessorManagement."
}
$epmObj = Get-ItemProperty -Path $qcpepParams -Name 'EnableProcessorManagement' -ErrorAction SilentlyContinue
if ($null -eq $epmObj -or [int]$epmObj.EnableProcessorManagement -ne 0) {
    $val = if ($null -eq $epmObj) { '<missing>' } else { $epmObj.EnableProcessorManagement }
    throw "ABORT: qcpep EnableProcessorManagement is '$val' (must be 0 to prevent BSOD 0x7E)."
}
Write-Host "Safety OK: qcpep\Parameters\EnableProcessorManagement = 0"

# Also verify Enum\ACPI\QCOM2519\*\Device Parameters\Parameters if present
$enumPaths = Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519' -ErrorAction SilentlyContinue
foreach ($inst in $enumPaths) {
    $devParams = Join-Path $inst.PSPath 'Device Parameters\Parameters'
    if (Test-Path $devParams) {
        $devEpm = Get-ItemProperty -Path $devParams -Name 'EnableProcessorManagement' -ErrorAction SilentlyContinue
        if ($null -ne $devEpm -and [int]$devEpm.EnableProcessorManagement -ne 0) {
            throw "ABORT: $devParams EnableProcessorManagement is $($devEpm.EnableProcessorManagement) (must be 0)."
        }
    }
}

# 3. Verify elishepss Start == 4 (Disabled)
$epssKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss'
if (Test-Path $epssKey) {
    $epssStart = (Get-ItemProperty -Path $epssKey -Name 'Start' -ErrorAction Stop).Start
    if ([int]$epssStart -ne 4) {
        throw "ABORT: elishepss Start is $epssStart (must be 4 / Disabled to prevent EPSS two-writer conflict)."
    }
    Write-Host "Safety OK: elishepss Start = 4 (Disabled)"
} else {
    Write-Host "Safety OK: elishepss service not present"
}

# 4. Set elishtsens ThermCtl = 0 when RegisterAsPep == 1
$tsensKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens'
if ($registerAsPep -eq 1) {
    if (Test-Path $tsensKey) {
        & reg.exe add 'HKLM\SYSTEM\CurrentControlSet\Services\elishtsens' /v ThermCtl /t REG_DWORD /d 0 /f | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to set elishtsens ThermCtl = 0" }
        Write-Host "Updated: elishtsens ThermCtl = 0 (read-only telemetry while elishpep owns EPSS)"
    } else {
        Write-Host "Note: elishtsens service key not present; skipping ThermCtl=0"
    }
} else {
    Write-Host "Dry-run mode (RegisterAsPep=0): leaving elishtsens ThermCtl unchanged."
}

# 5. Copy elishpep.sys to C:\Windows\System32\drivers\elishpep.sys and verify SHA1
$srcSys = 'C:\elish\pkg\elishpep\elishpep.sys'
$dstSys = 'C:\Windows\System32\drivers\elishpep.sys'
Copy-Item -LiteralPath $srcSys -Destination $dstSys -Force
$remoteSha1 = (Get-FileHash -LiteralPath $dstSys -Algorithm SHA1).Hash
if ($remoteSha1 -ne $expectedSha1) {
    throw "SHA1 mismatch after copy! Expected=$expectedSha1 Got=$remoteSha1"
}
Write-Host "Installed binary: $dstSys (SHA1=$remoteSha1)"

# 6. Register/configure elishpep boot-start kernel service (Start=0, Core Platform Extensions)
#    Boot-start PEP drivers calling PoFxRegisterPluginEx in DriverEntry load cleanly without a Root PnP device.
$svcReg = 'HKLM\SYSTEM\CurrentControlSet\Services\elishpep'
if (Test-Path "Registry::$svcReg") {
    & sc.exe config elishpep type= kernel start= boot error= normal group= "Core Platform Extensions" binPath= "\SystemRoot\System32\drivers\elishpep.sys" DisplayName= "elish Processor PEP Driver" | Out-Null
} else {
    & sc.exe create elishpep type= kernel start= boot error= normal group= "Core Platform Extensions" binPath= "\SystemRoot\System32\drivers\elishpep.sys" DisplayName= "elish Processor PEP Driver" | Out-Null
}
if ($LASTEXITCODE -ne 0) {
    throw "sc.exe create/config for elishpep failed (exit code $LASTEXITCODE)."
}

# Ensure exact ImagePath (REG_EXPAND_SZ), Start, Type, ErrorControl, Group in registry
& reg.exe add $svcReg /v ImagePath    /t REG_EXPAND_SZ /d '\SystemRoot\System32\drivers\elishpep.sys' /f | Out-Null
& reg.exe add $svcReg /v Type         /t REG_DWORD     /d 1 /f | Out-Null
& reg.exe add $svcReg /v Start        /t REG_DWORD     /d 0 /f | Out-Null
& reg.exe add $svcReg /v ErrorControl /t REG_DWORD     /d 1 /f | Out-Null
& reg.exe add $svcReg /v Group        /t REG_SZ        /d 'Core Platform Extensions' /f | Out-Null

# 7. Populate Parameters defaults and clear Guard=0 for a clean next boot
$paramsReg = "$svcReg\Parameters"
$dwords = [ordered]@{
    RegisterAsPep      = $registerAsPep
    EnableGuard        = 1
    Guard              = 0
    ThermEnable        = 1
    UseDiscreteStates  = 1
    EpssKeepalive      = 1
    ForceEpssWrite     = 0
    HandleLpi          = 0
    VerboseDebug       = 1
    SilverPerfScalePct = 100
    MaxLevelSilver     = '0xFFFFFFFF'
    MaxLevelGold       = '0xFFFFFFFF'
    MaxLevelPrime      = '0xFFFFFFFF'
}
foreach ($kv in $dwords.GetEnumerator()) {
    & reg.exe add $paramsReg /v $kv.Key /t REG_DWORD /d $kv.Value /f | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to set $paramsReg\$($kv.Key) = $($kv.Value)"
    }
}

Write-Host "`nConfigured elishpep service:"
& sc.exe qc elishpep
Write-Host "`nConfigured Parameters:"
& reg.exe query $paramsReg
'@

$remoteDeployScript = $remoteDeployTemplate.
    Replace('__EXPECTED_SHA1__', $localSha1).
    Replace('__REGISTER_AS_PEP__', $RegisterAsPep.ToString())

Invoke-RemotePowerShell -Target $HostAddr -ScriptText $remoteDeployScript

Write-Host "`n=== [5/5] Finalization ===" -ForegroundColor Cyan
if ($Reboot) {
    Write-Host "Reboot switch specified: rebooting $HostAddr in 5 seconds..." -ForegroundColor Yellow
    Invoke-RemotePowerShell -Target $HostAddr -ScriptText 'shutdown.exe /r /t 5 /c "elishpep deploy reboot"'
} else {
    Write-Host "Deployment complete (auto-reboot NOT requested)." -ForegroundColor Green
    Write-Host "Next steps:"
    Write-Host "  1. Reboot the tablet manually (or re-run with -Reboot)."
    Write-Host "  2. After boot, run: .\verify_elishpep.ps1 -HostAddr $HostAddr"
    Write-Host "  3. If needed, rollback via: .\rollback_elishpep.ps1 -HostAddr $HostAddr"
}
