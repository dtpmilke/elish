#Requires -RunAsAdministrator
param([switch]$Probe,[switch]$Retry)
$ErrorActionPreference = 'Stop'
$vm = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
$expectedPath = if ($Retry) { 'C:\ElishGuestRetry' } else { 'C:\ElishGuestSmoke' }
if ($PSScriptRoot -ne $expectedPath -or $vm.Model -ne 'Virtual Machine' -or
    $os.BuildNumber -ne '26100' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or (Confirm-SecureBootUEFI)) {
    throw 'Run only in the designated x64 Hyper-V test guest.'
}
$sys = Join-Path $PSScriptRoot 'ElishA6xxVm.sys'
$cat = Join-Path $PSScriptRoot 'ElishA6xxVm.cat'
$expectedSha = if ($Retry) { '3B2E295590A2DC27567EF1CA8BDB3185417A8D862649A071C131F267C8811002' } else {
    'CA1D31B98AD32358FD05C4EA1A1DA79E914DD9B6B104B3A372285FB15C444C6F'
}
if ((Get-FileHash -LiteralPath $sys).Hash -ne $expectedSha) {
    throw 'Unexpected AMD64 image hash.'
}
if (-not $Probe) {
    Start-Transcript -Path (Join-Path $PSScriptRoot 'prepare.log') -Append | Out-Null
    try {
        $certFile = 'C:\ElishGuestSmoke\LabSigner.cer'
        if (Test-Path -LiteralPath $certFile) {
            $publicCert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($certFile)
            $cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$($publicCert.Thumbprint)" -ErrorAction SilentlyContinue
        }
        if (-not $cert -or -not $cert.HasPrivateKey) {
            $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Elish VM smoke only' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(7)
            Export-Certificate -Cert $cert -FilePath $certFile -Force | Out-Null
        }
        foreach ($store in @('Root','TrustedPublisher')) {
            if (-not (Test-Path -LiteralPath "Cert:\LocalMachine\$store\$($cert.Thumbprint)")) {
                & certutil.exe -f -addstore $store $certFile
                if ($LASTEXITCODE) { throw "CertUtil LocalMachine $store exit $LASTEXITCODE" }
            }
        }
        & (Join-Path $PSScriptRoot 'signtool.exe') sign /fd SHA256 /sha1 $cert.Thumbprint $cat
        if ($LASTEXITCODE) { throw "SignTool exit $LASTEXITCODE" }
        if (-not $Retry) {
        foreach ($command in @('/set testsigning on','/dbgsettings serial debugport:1 baudrate:115200','/debug on')) {
            & bcdedit.exe ($command -split ' ')
            if ($LASTEXITCODE) { throw "Guest BCDEdit exit $LASTEXITCODE" }
        }
        $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\ElishGuestSmoke\Guest-Install.ps1 -Probe'
        Register-ScheduledTask -TaskName 'ElishGuestDriverSmoke' -Action $action -Trigger (New-ScheduledTaskTrigger -AtStartup) -User SYSTEM -RunLevel Highest | Out-Null
        }
    } finally { Stop-Transcript | Out-Null }
    if ($Retry) { & $PSCommandPath -Retry -Probe } else { Restart-Computer }
    return
}

Start-Transcript -Path (Join-Path $PSScriptRoot 'probe.log') -Append | Out-Null
try {
    $deadline = (Get-Date).AddMinutes(5)
    while (-not (Test-Path (Join-Path $PSScriptRoot 'trace-ready'))) {
        if ((Get-Date) -ge $deadline) { throw 'Host KD did not arm. Driver not staged.' }
        Start-Sleep -Seconds 3
    }
    if ((Get-AuthenticodeSignature -LiteralPath $cat).Status -ne 'Valid') { throw 'Invalid catalog signature.' }
    $hvci = (Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard -ClassName Win32_DeviceGuard).SecurityServicesRunning -contains 2
    if ($hvci) { throw 'HVCI is active. This run uses a test-signed catalog only.' }
    $hardwareId = 'ROOT\ELISHA6XXVM'
    if ($Retry) {
        & pnputil.exe /add-driver (Join-Path $PSScriptRoot 'ElishA6xxVm.inf')
        if ($LASTEXITCODE) { throw "Failed to stage the newer package: $LASTEXITCODE" }
    }
    & (Join-Path $PSScriptRoot 'devgen.exe') /add /bus ROOT /hardwareid $hardwareId
    if ($LASTEXITCODE) { throw "DevGen exit $LASTEXITCODE" }
    & pnputil.exe /add-driver (Join-Path $PSScriptRoot 'ElishA6xxVm.inf') /install
    Write-Host "PNPUTIL_INSTALL_EXIT=$LASTEXITCODE"
    & pnputil.exe /enum-devices /deviceid $hardwareId /drivers
    Get-PnpDevice -PresentOnly | Where-Object InstanceId -like 'ROOT\*' | ForEach-Object {
        $ids = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_HardwareIds -ErrorAction SilentlyContinue
        if ($ids.Data -contains $hardwareId) {
            Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_ProblemCode,DEVPKEY_Device_ProblemStatus -ErrorAction SilentlyContinue
            & pnputil.exe /remove-device $_.InstanceId
        }
    }
} finally {
    if (-not $Retry) { Disable-ScheduledTask -TaskName 'ElishGuestDriverSmoke' | Out-Null }
    Stop-Transcript | Out-Null
}
