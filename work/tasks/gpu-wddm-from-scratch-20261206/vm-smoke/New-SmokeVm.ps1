#Requires -Version 5.1
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$vmName = 'Elish-A6xx-Smoke-x64'
$iso = Join-Path $PSScriptRoot 'Windows11-LTSC-2024-x64.iso'
$vmPath = Join-Path $PSScriptRoot 'hyperv'
$disk = Join-Path $vmPath 'Elish-A6xx-Smoke-x64.vhdx'

Start-Transcript -Path (Join-Path $PSScriptRoot 'provision.log') -Append | Out-Null
try {
    if ((Get-VM -Name $vmName -ErrorAction SilentlyContinue) -or
        (Test-Path -LiteralPath $disk)) {
        throw 'The target VM or disk already exists. Inspect it before retrying.'
    }

    New-Item -ItemType Directory -Path $vmPath -Force | Out-Null
    $vm = New-VM -Name $vmName -Generation 2 -MemoryStartupBytes 8GB -Path $vmPath -NewVHDPath $disk -NewVHDSizeBytes 80GB
    Set-VM -VM $vm -ProcessorCount 4 -AutomaticStartAction Nothing -AutomaticCheckpointsEnabled $false
    Get-VMNetworkAdapter -VM $vm | Where-Object SwitchName | Disconnect-VMNetworkAdapter
    Set-VMFirmware -VM $vm -EnableSecureBoot On -SecureBootTemplate MicrosoftWindows
    Set-VMKeyProtector -VMName $vmName -NewLocalKeyProtector
    Enable-VMTPM -VMName $vmName
    Get-VM -Name $vmName | Format-List Name,Id,State,Generation
    Write-Output 'VM_CREATED_WAITING_FOR_ISO'
    $deadline = (Get-Date).AddMinutes(90)
    while ((Get-Item -LiteralPath $iso -ErrorAction SilentlyContinue).Length -ne 5112850432) {
        if ((Get-Date) -ge $deadline) { throw 'Timed out waiting for the Windows x64 ISO.' }
        Start-Sleep -Seconds 5
    }
    if ((Get-FileHash -LiteralPath $iso).Hash -ne '67CEC5865EAA037A72DDC633A717A10A2BED50778862267223DDB9C60EF5DA68') {
        throw 'Windows x64 ISO hash mismatch.'
    }
    $dvd = Add-VMDvdDrive -VM $vm -Path $iso -Passthru
    Set-VMFirmware -VM $vm -FirstBootDevice $dvd
    Start-VM -VM $vm
    Get-VM -Name $vmName | Format-List Name,Id,State,Generation
    Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\vmconnect.exe') -ArgumentList @('localhost', $vmName) -WindowStyle Normal
} finally {
    Stop-Transcript | Out-Null
}
