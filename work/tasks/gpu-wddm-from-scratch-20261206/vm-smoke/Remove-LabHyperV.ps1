#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$id = [guid]'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
$name = 'Elish-A6xx-Smoke-x64'
$pipe = '\\.\pipe\ElishA6xxSmoke'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'hyperv')).Path
$base = Join-Path $root "$name.vhdx"
$leaf = Join-Path $root "${name}_FFCA5C80-6F09-42AC-968B-81DD2E96F080.avhdx"
Start-Transcript -Path (Join-Path $PSScriptRoot 'remove-hyperv.log') -Append | Out-Null
try {
    $vm = Get-VM -Id $id
    if ($vm.Name -ne $name -or (Get-VMComPort -VM $vm -Number 1).Path -ne $pipe) {
        throw 'Unexpected VM or COM pipe.'
    }
    $drives = @(Get-VMHardDiskDrive -VM $vm)
    $checkpoint = @(Get-VMSnapshot -VM $vm)
    $merged = $checkpoint.Count -eq 0 -and $drives[0].Path -eq $base -and -not (Test-Path -LiteralPath $leaf)
    if ($drives.Count -ne 1 -or (-not $merged -and ($drives[0].Path -ne $leaf -or
        $checkpoint.Count -ne 1 -or $checkpoint[0].Name -ne 'Before-A6xx-test'))) {
        throw 'Unexpected disk or checkpoint inventory.'
    }
    foreach ($path in $(if ($merged) { @($base) } else { @($leaf, $base) })) {
        $item = Get-Item -LiteralPath $path
        if ($item.DirectoryName -ne $root -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Unsafe disk path: $path"
        }
    }
    if ((-not $merged -and (Get-VHD -Path $leaf).ParentPath -ne $base) -or (Get-VHD -Path $base).ParentPath) {
        throw 'Unexpected checkpoint parent chain.'
    }
    $otherDrives = @(Get-VM | Where-Object Id -ne $id | Get-VMHardDiskDrive)
    if ($otherDrives.Path -contains $base -or $otherDrives.Path -contains $leaf) {
        throw 'A second VM references a lab disk.'
    }
    if ($vm.State -eq 'Running') { Stop-VM -VM $vm }
    if ((Get-VM -Id $id).State -ne 'Off') { throw 'VM did not stop cleanly.' }
    $kd = @(Get-CimInstance Win32_Process -Filter "Name='kd.exe'" |
        Where-Object { $_.CommandLine -like "*port=$pipe,*" })
    if ($kd.Count -gt 1) { throw 'Multiple debug processes on the lab pipe.' }
    if ($kd.Count -eq 1) { Stop-Process -Id $kd[0].ProcessId }
    if (-not $merged) { Remove-VMSnapshot -VMSnapshot $checkpoint[0] -Confirm:$false }
    $deadline = (Get-Date).AddMinutes(10)
    while ((Test-Path -LiteralPath $leaf) -or (Get-VMHardDiskDrive -VM $vm).Path -ne $base) {
        if ((Get-Date) -ge $deadline) { throw 'Checkpoint merge did not finish.' }
        Start-Sleep -Seconds 3
    }
    if (@(Get-VMSnapshot -VM $vm).Count -ne 0) { throw 'The checkpoint still exists.' }
    $deadline = (Get-Date).AddMinutes(2)
    do {
        try {
            $current = Get-VM -Id $id
            if ($current.State -ne 'Off') { throw 'The confirmed target is no longer off.' }
            Remove-VM -VM $current -Force
            break
        } catch {
            Write-Host $_.Exception.Message
            if ((Get-Date) -ge $deadline) { throw }
            Start-Sleep -Seconds 3
        }
    } while ($true)
    $remaining = Get-VM | Where-Object Id -eq $id
    if ($remaining) { throw 'VM registration still exists.' }
    if ((Get-VHD -Path $base).Attached) { throw 'Base disk is still attached.' }
    Remove-Item -LiteralPath $base
    if ((Test-Path -LiteralPath $base) -or (Test-Path -LiteralPath $leaf)) {
        throw 'A lab disk still exists.'
    }
    Write-Output 'HYPERV_VM_CHECKPOINT_AND_DISKS_REMOVED'
} finally {
    Stop-Transcript | Out-Null
}
