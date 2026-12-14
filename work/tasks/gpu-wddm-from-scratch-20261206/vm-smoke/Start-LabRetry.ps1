#Requires -RunAsAdministrator
param([switch]$PnPTrace,[switch]$PnPDetail)
$ErrorActionPreference = 'Stop'
$traceName = if ($PnPDetail) { 'pnp-detail' } elseif ($PnPTrace) { 'pnp-trace' } else { 'retry' }
Start-Transcript -Path (Join-Path $PSScriptRoot "$traceName-host.log") -Append | Out-Null
try {
    $vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
    $pipe = '\\.\pipe\ElishA6xxSmoke'
    if ($vm.Name -ne 'Elish-A6xx-Smoke-x64') { throw 'Unexpected VM name.' }
    $vm | Format-List Name,State
    Get-VMComPort -VM $vm -Number 1 | Format-List Number,Path
    if ((Get-VMComPort -VM $vm -Number 1).Path -ne $pipe) { throw 'Unexpected lab serial pipe.' }
    if ($vm.State -eq 'Running') { Stop-VM -VM $vm }
    if ((Get-VM -Id $vm.Id).State -ne 'Off') { throw 'Lab VM did not stop cleanly.' }
    $old = @(Get-CimInstance Win32_Process -Filter "Name='kd.exe'" | Where-Object { $_.CommandLine -like "*port=$pipe,*" })
    if ($old.Count -gt 1) { throw 'Multiple dedicated KD processes.' }
    if ($old.Count -eq 1) { Stop-Process -Id $old[0].ProcessId }
    Start-VM -VM $vm
    $kit = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
    $kdLog = Join-Path $PSScriptRoot $(if ($PnPDetail) { 'kd-pnp-detail.log' } elseif ($PnPTrace) { 'kd-pnp-trace.log' } else { 'kd-retry-smoke.log' })
    $init = Join-Path $PSScriptRoot $(if ($PnPDetail) { 'kd-pnp-detail.kd' } elseif ($PnPTrace) { 'kd-pnp-trace.kd' } else { 'kd-retry-init.kd' })
    $marker = if ($PnPTrace -or $PnPDetail) { '^ELISH_VM_PNP_ARMED\s*$' } else { '^ELISH_VM_RETRY_ARMED\s*$' }
    $kd = Join-Path $kit 'Debuggers\x64\kd.exe'
    $argsKd = '-d -k com:pipe,port={0},resets=0,reconnect -logou "{1}" -cf "{2}"' -f $pipe,$kdLog,$init
    $debugger = Start-Process -FilePath $kd -ArgumentList $argsKd -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
    $deadline = (Get-Date).AddMinutes(3)
    do {
        if ($debugger.HasExited) { throw 'Lab debugger exited.' }
        if ((Test-Path -LiteralPath $kdLog) -and (Select-String -LiteralPath $kdLog -Pattern $marker -Quiet)) { break }
        if ((Get-Date) -ge $deadline) { throw 'Lab debugger was not armed.' }
        Start-Sleep -Seconds 3
    } while ($true)
    $pkg = Join-Path (Split-Path -Parent $PSScriptRoot) 'package-vm'
    $files = @(
        (Join-Path $pkg 'ElishA6xxVm.inf')
        (Join-Path $pkg 'ElishA6xxVm.sys')
        (Join-Path $pkg 'ElishA6xxVm.cat')
        (Join-Path $kit 'bin\10.0.26100.0\x64\signtool.exe')
        (Join-Path $kit 'Tools\10.0.26100.0\x64\devgen.exe')
        (Join-Path $PSScriptRoot 'Guest-Install.ps1')
        $init
    )
    if ($PnPTrace) { $files += Join-Path $PSScriptRoot 'PnP-Matrix.ps1' }
    if ($PnPDetail) { $files = @($init) }
    foreach ($file in $files) {
        $name = if ($file -eq $init) { 'trace-ready' } else { Split-Path -Leaf $file }
        $destination = 'C:\ElishGuestRetry\' + $name
        $deadline = (Get-Date).AddMinutes(2)
        do {
            try {
                Copy-VMFile -VM $vm -SourcePath $file -DestinationPath $destination -CreateFullPath -FileSource Host -Force
                break
            } catch {
                if ((Get-Date) -ge $deadline) { throw }
                Start-Sleep -Seconds 4
            }
        } while ($true)
    }
    Write-Host 'GUEST_RETRY_READY'
} catch {
    Write-Host "GUEST_RETRY_ERROR=$($_.Exception.Message)"
    throw
} finally {
    Stop-Transcript | Out-Null
}
