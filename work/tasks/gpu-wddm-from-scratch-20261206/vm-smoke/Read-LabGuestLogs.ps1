#Requires -RunAsAdministrator
param([switch]$Retry)
$ErrorActionPreference = 'Stop'
Start-Transcript -Path (Join-Path $PSScriptRoot 'read-guest.log') -Append | Out-Null
try {
    $vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
    if ($vm.Name -ne 'Elish-A6xx-Smoke-x64') { throw 'Unexpected VM.' }
    $disks = @(Get-VMHardDiskDrive -VM $vm)
    if ($disks.Count -ne 1) { throw 'Unexpected disk count.' }
    $leaf = $disks[0].Path
    $folder = Join-Path $PSScriptRoot 'hyperv'
    $expected = Join-Path $folder 'Elish-A6xx-Smoke-x64.vhdx'
    $path = $leaf
    while ($path -ne $expected) {
        if ([IO.Path]::GetDirectoryName($path) -ne $folder -or
            [IO.Path]::GetExtension($path) -ne '.avhdx') { throw 'Unexpected lab disk path.' }
        $path = (Get-VHD -Path $path).ParentPath
        if (-not $path) { throw 'Invalid checkpoint chain.' }
    }
    if ($vm.State -ne 'Off') { Stop-VM -VM $vm }
    $mounted = Mount-VHD -Path $leaf -ReadOnly -NoDriveLetter -Passthru
    $access = $null
    $part = $null
    try {
        $disk = $mounted | Get-Disk
        if ($disk.IsBoot -or $disk.IsSystem -or -not $disk.IsReadOnly) { throw 'Unexpected mounted disk state.' }
        if ($disk.IsOffline) { $disk | Set-Disk -IsOffline $false }
        $part = $disk | Get-Partition | Where-Object { $_.GptType -eq '{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}' } | Sort-Object Size -Descending | Select-Object -First 1
        if (-not $part) { throw 'Guest data partition not found.' }
        $access = (Join-Path $PSScriptRoot 'readonly-guest-mount') + '\'
        New-Item -ItemType Directory -Path $access -Force | Out-Null
        $part | Add-PartitionAccessPath -AccessPath $access
        $root = $access
        $guestFolder = if ($Retry) { 'ElishGuestRetry' } else { 'ElishGuestSmoke' }
        $capturePrefix = if ($Retry) { 'captured-retry-' } else { 'captured-' }
        if (-not (Test-Path -LiteralPath (Join-Path $root "$guestFolder\Guest-Install.ps1"))) {
            throw 'Guest log volume not found.'
        }
        foreach ($name in @('prepare.log', 'probe.log', 'pnp-matrix.log')) {
            $file = Join-Path $root "$guestFolder\$name"
            if (Test-Path -LiteralPath $file) {
                Copy-Item -LiteralPath $file -Destination (Join-Path $PSScriptRoot "$capturePrefix$name") -Force
            }
        }
        $setup = Join-Path $root 'Windows\INF\setupapi.dev.log'
        if (Test-Path -LiteralPath $setup) {
            Copy-Item -LiteralPath $setup -Destination (Join-Path $PSScriptRoot "${capturePrefix}setupapi.dev.log") -Force
        }
        foreach ($module in $(if (-not $Retry) { @('dxgkrnl.sys','dxgmms2.sys') })) {
            $file = Join-Path $root "Windows\System32\drivers\$module"
            if (Test-Path -LiteralPath $file) {
                Copy-Item -LiteralPath $file -Destination (Join-Path $PSScriptRoot "guest-$module") -Force
            }
        }
        Write-Host 'LAB_GUEST_LOGS_CAPTURED'
    } finally {
        if ($part -and $access) { $part | Remove-PartitionAccessPath -AccessPath $access -ErrorAction SilentlyContinue }
        Dismount-VHD -Path $leaf
    }
} catch {
    Write-Host "GUEST_LOG_ERROR=$($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
