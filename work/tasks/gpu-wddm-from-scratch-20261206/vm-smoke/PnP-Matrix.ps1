#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$computer = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
if ($PSScriptRoot -ne 'C:\ElishGuestRetry' -or $computer.Model -ne 'Virtual Machine' -or
    $os.BuildNumber -ne '26100' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or (Confirm-SecureBootUEFI)) {
    throw 'Run only in the designated x64 Hyper-V test guest.'
}
$driverStore = Join-Path $env:SystemRoot 'System32\DriverStore\FileRepository'
$installedHashes = Get-ChildItem -LiteralPath $driverStore -Directory -Filter 'elisha6xxvm.inf_amd64_*' | ForEach-Object {
    $image = Join-Path $_.FullName 'ElishA6xxVm.sys'
    if (Test-Path -LiteralPath $image) { (Get-FileHash -LiteralPath $image).Hash }
}
if ($installedHashes -notcontains '3B2E295590A2DC27567EF1CA8BDB3185417A8D862649A071C131F267C8811002') {
    throw 'The guest driver store does not contain the v0.3 AMD64 image.'
}
$ready = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'trace-ready') -Raw
if ($ready -notmatch 'ELISH_VM_PNP_ARMED') { throw 'Host PnP trace is not armed.' }
$hardwareId = 'ROOT\ELISHA6XXVM'
$devgen = Join-Path $PSScriptRoot 'devgen.exe'
Start-Transcript -Path (Join-Path $PSScriptRoot 'pnp-matrix.log') -Append | Out-Null
try {
    foreach ($bus in @('ROOT', 'SWD')) {
        Write-Host "MATRIX_BEGIN bus=$bus time=$([DateTime]::UtcNow.ToString('o'))"
        $before = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.Present -and $_.HardwareID -contains $hardwareId })
        if ($before.Count) { throw 'A matching device is already present. No new device was created.' }
        try {
            & $devgen /add /bus $bus /hardwareid $hardwareId
            if ($LASTEXITCODE) { throw "DevGen exit $LASTEXITCODE for $bus" }
            $deadline = [DateTime]::UtcNow.AddSeconds(15)
            do {
                $devices = @(Get-CimInstance Win32_PnPEntity | Where-Object { $_.Present -and $_.HardwareID -contains $hardwareId })
                if ($devices.Count -gt 0) { break }
                Start-Sleep -Milliseconds 500
            } while ([DateTime]::UtcNow -lt $deadline)
            if ($devices.Count -ne 1) { throw "Expected one matching test device, got $($devices.Count)." }
            & pnputil.exe /enum-devices /instanceid $devices[0].PNPDeviceID /drivers
            $properties = Get-PnpDeviceProperty -InstanceId $devices[0].PNPDeviceID -KeyName DEVPKEY_Device_ProblemCode,DEVPKEY_Device_ProblemStatus
            $properties | ForEach-Object { Write-Host ('{0}=0x{1:X8}' -f $_.KeyName, $_.Data) }
        } finally {
            Get-CimInstance Win32_PnPEntity | Where-Object { $_.Present -and $_.HardwareID -contains $hardwareId } | ForEach-Object {
                & pnputil.exe /remove-device $_.PNPDeviceID
                if ($LASTEXITCODE) { throw "Failed to remove test instance $($_.PNPDeviceID)." }
            }
        }
        Write-Host "MATRIX_END bus=$bus time=$([DateTime]::UtcNow.ToString('o'))"
    }
} finally {
    Stop-Transcript | Out-Null
}
