#Requires -Version 5.1
#Requires -RunAsAdministrator
param(
    [Parameter(Mandatory)][ValidateSet('DebugFirmware', 'Prepare', 'Probe')][string]$Phase,
    [PSCredential]$GuestCredential
)
$ErrorActionPreference = 'Stop'
$vmName = 'Elish-A6xx-Smoke-x64'
$vm = Get-VM -Name $vmName
$expectedDisk = Join-Path $PSScriptRoot 'hyperv\Elish-A6xx-Smoke-x64.vhdx'
$disks = @(Get-VMHardDiskDrive -VM $vm)
if ($vm.Generation -ne 2 -or $disks.Count -ne 1) {
    throw 'VM does not match the dedicated lab disk.'
}
$diskPath = $disks[0].Path
while ($diskPath -ne $expectedDisk) {
    if ([IO.Path]::GetDirectoryName($diskPath) -ne (Split-Path -Parent $expectedDisk) -or
        [IO.Path]::GetExtension($diskPath) -ne '.avhdx') { throw 'Unexpected guest disk path.' }
    $diskPath = (Get-VHD -Path $diskPath).ParentPath
    if (-not $diskPath) { throw 'Lab checkpoint has no parent.' }
}
if (Get-VMNetworkAdapter -VM $vm | Where-Object SwitchName) {
    throw 'Disconnect the lab guest network before testing.'
}
if ($Phase -eq 'DebugFirmware') {
    if ($vm.State -ne 'Off') { throw 'Shut down the lab guest first.' }
    Checkpoint-VM -VM $vm -SnapshotName 'Before-A6xx-test'
    Set-VMFirmware -VM $vm -EnableSecureBoot Off
    Set-VMComPort -VMName $vmName -Number 1 -Path '\\.\pipe\ElishA6xxSmoke'
    Start-VM -VM $vm
    return
}
if ($null -eq $GuestCredential) {
    $GuestCredential = Get-Credential -Message 'Local administrator account in the isolated x64 guest'
}
if ($null -eq $GuestCredential) { throw 'Guest credentials required.' }
$session = New-PSSession -VMId $vm.Id -Credential $GuestCredential
try {
    $guestDirectory = 'C:\ElishA6xxSmoke'
    $expectedSysHash = 'CA1D31B98AD32358FD05C4EA1A1DA79E914DD9B6B104B3A372285FB15C444C6F'
    if ($Phase -eq 'Prepare') {
        $kit = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
        $pkg = Join-Path (Split-Path -Parent $PSScriptRoot) 'package-vm'
        $src = @(
            (Join-Path $pkg 'ElishA6xxVm.inf')
            (Join-Path $pkg 'ElishA6xxVm.sys')
            (Join-Path $pkg 'ElishA6xxVm.cat')
            (Join-Path $kit 'bin\10.0.26100.0\x64\signtool.exe')
            (Join-Path $kit 'Tools\10.0.26100.0\x64\devgen.exe')
        )
        if ((Get-FileHash -LiteralPath $src[1]).Hash -ne $expectedSysHash) {
            throw 'The AMD64 image differs from the audited map.'
        }
        Invoke-Command -Session $session -ArgumentList $guestDirectory -ScriptBlock {
            param($directory)
            if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or
                (Get-CimInstance Win32_OperatingSystem).BuildNumber -ne '26100' -or
                (Get-CimInstance Win32_ComputerSystem).Model -ne 'Virtual Machine' -or
                (Confirm-SecureBootUEFI)) { throw 'Unexpected guest architecture, build or firmware state.' }
            New-Item -Path $directory -ItemType Directory -ErrorAction Stop | Out-Null
        }
        Copy-Item -LiteralPath $src -Destination $guestDirectory -ToSession $session
        Invoke-Command -Session $session -ArgumentList $guestDirectory -ScriptBlock {
            param($directory)
            $ErrorActionPreference = 'Stop'
            $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Elish VM smoke only' -CertStoreLocation 'Cert:\CurrentUser\My' -NotAfter (Get-Date).AddDays(7)
            $certFile = Join-Path $directory 'LabSigner.cer'
            Export-Certificate -Cert $cert -FilePath $certFile | Out-Null
            Import-Certificate -FilePath $certFile -CertStoreLocation 'Cert:\LocalMachine\Root' | Out-Null
            Import-Certificate -FilePath $certFile -CertStoreLocation 'Cert:\LocalMachine\TrustedPublisher' | Out-Null
            $cat = Join-Path $directory 'ElishA6xxVm.cat'
            & (Join-Path $directory 'signtool.exe') sign /fd SHA256 /sha1 $cert.Thumbprint $cat
            if ($LASTEXITCODE) { throw "SignTool exit $LASTEXITCODE" }
            Get-AuthenticodeSignature -LiteralPath $cat | Format-List Status,StatusMessage
            Get-FileHash -LiteralPath $cat,(Join-Path $directory 'ElishA6xxVm.sys') | Format-List
            & bcdedit.exe /set testsigning on
            if ($LASTEXITCODE) { throw "Guest TESTSIGNING exit $LASTEXITCODE" }
            & bcdedit.exe /dbgsettings serial debugport:1 baudrate:115200
            if ($LASTEXITCODE) { throw "Guest debugger settings exit $LASTEXITCODE" }
            & bcdedit.exe /debug on
            if ($LASTEXITCODE) { throw "Guest debugging exit $LASTEXITCODE" }
        }
        Write-Output 'Guest preparation complete. Attach debugger and reboot guest before Probe.'
        return
    }
    $reportFiles = Invoke-Command -Session $session -ArgumentList $guestDirectory,$expectedSysHash -ScriptBlock {
        param($directory, $expectedHash)
        $ErrorActionPreference = 'Stop'
        $sys = Join-Path $directory 'ElishA6xxVm.sys'
        $cat = Join-Path $directory 'ElishA6xxVm.cat'
        if ((Get-FileHash -LiteralPath $sys).Hash -ne $expectedHash -or
            (Get-AuthenticodeSignature -LiteralPath $cat).Status -ne 'Valid') {
            throw 'Guest package hash or signed catalog verification failed.'
        }
        $since = Get-Date
        $tag = $since.ToString('yyyyMMdd-HHmmss')
        $transcript = Join-Path $directory "guest-probe-$tag.log"
        $setupLog = Join-Path $directory "setupapi-$tag.dev.log"
        Start-Transcript -Path $transcript -NoClobber | Out-Null
        try {
            $hvci = (Get-CimInstance -Namespace root/Microsoft/Windows/DeviceGuard -ClassName Win32_DeviceGuard).SecurityServicesRunning -contains 2
            Write-Host "HVCI_RUNNING=$hvci"
            if ($hvci) { throw 'HVCI is active. This lab package has a test-signed catalog only.' }
            $hardwareId = 'ROOT\ELISHA6XXVM'
            function Find-SmokeDevnode {
                Get-PnpDevice -PresentOnly | Where-Object InstanceId -like 'ROOT\*' | Where-Object {
                    $ids = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_HardwareIds' -ErrorAction SilentlyContinue
                    $ids.Data -contains $hardwareId
                }
            }
            if (Find-SmokeDevnode) { throw 'A matching test devnode already exists.' }
            & (Join-Path $directory 'devgen.exe') /add /bus ROOT /hardwareid $hardwareId | Out-Host
            $devgenExit = $LASTEXITCODE
            if ($devgenExit) { throw "DevGen exit $devgenExit" }
            $devices = @(Find-SmokeDevnode)
            if ($devices.Count -ne 1) { throw 'Expected one lab devnode after DevGen.' }
            $instanceId = $devices[0].InstanceId
            & pnputil.exe /add-driver (Join-Path $directory 'ElishA6xxVm.inf') /install | Out-Host
            $installExit = $LASTEXITCODE
            Write-Host "PNPUTIL_INSTALL_EXIT=$installExit"
            & pnputil.exe /enum-devices /instanceid $instanceId /drivers | Out-Host
            & pnputil.exe /enum-devices /instanceid $instanceId /services | Out-Host
            Get-PnpDeviceProperty -InstanceId $instanceId -KeyName DEVPKEY_Device_ProblemCode,DEVPKEY_Device_ProblemStatus -ErrorAction SilentlyContinue | Format-Table KeyName,Data | Out-Host
            & pnputil.exe /remove-device $instanceId | Out-Host
            Write-Host "PNPUTIL_REMOVE_EXIT=$LASTEXITCODE"
            if ($installExit) { throw "PnPUtil install exit $installExit" }
        } catch {
            Write-Host "PROBE_ERROR=$($_.Exception.Message)"
        } finally {
            Get-WinEvent -FilterHashtable @{
                LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-PnP'; StartTime = $since
            } -MaxEvents 30 -ErrorAction SilentlyContinue | Format-List TimeCreated,Id,Message | Out-Host
            Get-WinEvent -FilterHashtable @{
                LogName = 'Microsoft-Windows-CodeIntegrity/Operational'; StartTime = $since
            } -MaxEvents 30 -ErrorAction SilentlyContinue | Format-List TimeCreated,Id,Message | Out-Host
            Stop-Transcript | Out-Null
            Copy-Item -LiteralPath (Join-Path $env:windir 'INF\setupapi.dev.log') -Destination $setupLog
        }
        $transcript
        $setupLog
    }
    Copy-Item -LiteralPath $reportFiles -FromSession $session -Destination $PSScriptRoot
    $reportName = Split-Path -Leaf $reportFiles[0]
    if (Select-String -LiteralPath (Join-Path $PSScriptRoot $reportName) -Pattern '^PROBE_ERROR=') {
        throw "Guest probe encountered an error. Evidence saved as $reportName."
    }
} finally {
    Remove-PSSession $session
}
