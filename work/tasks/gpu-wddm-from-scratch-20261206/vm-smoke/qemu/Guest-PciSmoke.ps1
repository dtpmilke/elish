#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$id = 'PCI\VEN_1AF4&DEV_1050'
$sysHash = '3B2E295590A2DC27567EF1CA8BDB3185417A8D862649A071C131F267C8811002'
$guestRoot = 'C:\ElishQemuSmoke'
$computer = Get-CimInstance Win32_ComputerSystem
$firmware = Get-CimInstance Win32_BIOS
$secureBoot = Get-ItemPropertyValue -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' `
    -Name UEFISecureBootEnabled -ErrorAction SilentlyContinue
if ($PSScriptRoot -ne $guestRoot -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or
    $computer.Model -notmatch 'QEMU|Standard PC' -or $secureBoot -eq 1 -or
    (Get-CimInstance Win32_OperatingSystem).BuildNumber -ne '26100') {
    throw "Unexpected test guest: $($computer.Manufacturer) $($computer.Model) $($firmware.Manufacturer)."
}
Start-Transcript -Path (Join-Path $guestRoot 'guest-pci-smoke.log') -Append | Out-Null
try {
    & bcdedit.exe /enum '{current}'
    if ($LASTEXITCODE) { throw 'Unable to verify guest boot settings.' }
    $manifest = Join-Path $guestRoot 'lifecycle-hashes.json'
    if (Test-Path -LiteralPath $manifest) {
        $hashes = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
        $packages = @(
            @{ name = 'package-baseline'; hash = $hashes.baseline }
            @{ name = 'package-lifecycle'; hash = $hashes.lifecycle }
        )
    } else {
        $packages = @(@{ name = 'package'; hash = $sysHash })
    }
    foreach ($package in $packages) {
        $package.path = Join-Path $guestRoot $package.name
        if ((Get-FileHash -LiteralPath (Join-Path $package.path 'ElishA6xxVm.sys')).Hash -ne $package.hash) {
            throw "Unexpected AMD64 SYS hash in $($package.name)."
        }
    }
    $device = @(Get-PnpDevice -PresentOnly | Where-Object InstanceId -like "$id*")
    if ($device.Count -ne 1) { throw "Expected a single $id endpoint. Got $($device.Count)." }
    & pnputil.exe /enum-devices /instanceid $device[0].InstanceId /drivers
    $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Elish isolated QEMU PCI smoke' `
        -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(7)
    try {
        $certFile = Join-Path $PSScriptRoot 'guest-signing.cer'
        Export-Certificate -Cert $cert -FilePath $certFile -Force | Out-Null
        foreach ($store in @('Root', 'TrustedPublisher')) {
            & certutil.exe -f -addstore $store $certFile
            if ($LASTEXITCODE) { throw "CertUtil LocalMachine $store exit $LASTEXITCODE" }
        }
        foreach ($package in $packages) {
            $cat = Join-Path $package.path 'ElishA6xxVm.cat'
            & (Join-Path $guestRoot 'package\signtool.exe') sign /fd SHA256 /sha1 $cert.Thumbprint $cat
            if ($LASTEXITCODE) { throw "SignTool exit $LASTEXITCODE" }
            if ((Get-AuthenticodeSignature -LiteralPath $cat).Status -ne 'Valid') {
                throw "Catalog signature invalid for $($package.name)."
            }
        }
    } finally {
        Remove-Item -LiteralPath "Cert:\CurrentUser\My\$($cert.Thumbprint)"
    }
    $device.InstanceId | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'pci-instance.txt')
    foreach ($package in $packages) {
        Write-Host "PCI_PACKAGE_BEGIN=$($package.name)"
        & pnputil.exe /add-driver (Join-Path $package.path 'ElishA6xxVm.inf') /install
        $installExit = $LASTEXITCODE
        Write-Host "PNPUTIL_EXIT=$installExit"
        if ($installExit -notin @(0, 3010)) { throw "PnPUtil install failed for $($package.name)." }
        & pnputil.exe /enum-devices /instanceid $device[0].InstanceId /drivers
        Get-PnpDeviceProperty -InstanceId $device[0].InstanceId -KeyName DEVPKEY_Device_ProblemCode,DEVPKEY_Device_ProblemStatus |
            ForEach-Object { Write-Host ('{0}=0x{1:X8}' -f $_.KeyName, $_.Data) }
    }
    Write-Host 'PCI_SMOKE_COMPLETE'
} finally {
    Stop-Transcript | Out-Null
}
