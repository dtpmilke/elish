#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'guest-copy.log'
Start-Transcript -Path $log -Append | Out-Null
try {
    $vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
    if ($vm.Name -ne 'Elish-A6xx-Smoke-x64') { throw 'Unexpected VM.' }
    Get-VMNetworkAdapter -VM $vm | Format-Table Name,SwitchName
    Get-VMNetworkAdapter -VM $vm | Where-Object SwitchName | Disconnect-VMNetworkAdapter
    $waiting = Get-CimInstance Win32_Process -Filter 'ProcessId=11344'
    if ($waiting.Name -eq 'powershell.exe' -and $waiting.CommandLine -like '*\vm-smoke\Run-LabSmoke.ps1*') {
        Stop-Process -Id $waiting.ProcessId
    }
    if (-not (Get-VMSnapshot -VM $vm -Name 'Before-A6xx-test' -ErrorAction SilentlyContinue)) {
        if ($vm.State -ne 'Off') { Stop-VM -VM $vm }
        & (Join-Path $PSScriptRoot 'Invoke-GuestSmoke.ps1') -Phase DebugFirmware
    }
    $items = @(Get-VMIntegrationService -VM $vm)
    $items | Format-Table Name,Id,Enabled
    $copy = @($items | Where-Object { $_.Id -match '6c09bb55-d683-4da0-8931-c9bf705f6480' -or $_.Name -match 'Guest Service Interface|\u0433\u043e\u0441\u0442\u0435\u0432.*\u0441\u043b\u0443\u0436\u0431' })
    if ($copy.Count -ne 1) { throw 'Cannot identify Guest Service Interface.' }
    $copy | Enable-VMIntegrationService
    $kit = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
    $pkg = Join-Path (Split-Path -Parent $PSScriptRoot) 'package-vm'
    $files = @(
        (Join-Path $pkg 'ElishA6xxVm.inf')
        (Join-Path $pkg 'ElishA6xxVm.sys')
        (Join-Path $pkg 'ElishA6xxVm.cat')
        (Join-Path $kit 'bin\10.0.26100.0\x64\signtool.exe')
        (Join-Path $kit 'Tools\10.0.26100.0\x64\devgen.exe')
        (Join-Path $PSScriptRoot 'Guest-Install.ps1')
    )
    foreach ($file in $files) {
        $destination = 'C:\ElishGuestSmoke\' + (Split-Path -Leaf $file)
        $deadline = (Get-Date).AddMinutes(2)
        do {
            try {
                Copy-VMFile -VM $vm -SourcePath $file -DestinationPath $destination -CreateFullPath -FileSource Host
                break
            } catch {
                if ((Get-Date) -ge $deadline) { throw }
                Start-Sleep -Seconds 5
            }
        } while ($true)
    }
    Write-Host 'GUEST_FILES_STAGED'
    $kd = Join-Path $kit 'Debuggers\x64\kd.exe'
    $init = Join-Path $PSScriptRoot 'guest-kd-init.kd'
    $kdLog = Join-Path $PSScriptRoot 'kd-console-smoke.log'
    $argsKd = '-n -d -k com:pipe,port=\\.\pipe\ElishA6xxSmoke,resets=0,reconnect -logou "{0}" -cf "{1}"' -f $kdLog,$init
    $kdProcess = Start-Process -FilePath $kd -ArgumentList $argsKd -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
    Write-Host "GUEST_COMMAND_READY KD_PID=$($kdProcess.Id)"
    $deadline = (Get-Date).AddMinutes(20)
    do {
        if ($kdProcess.HasExited) { throw 'Dedicated guest debugger exited.' }
        if ((Test-Path -LiteralPath $kdLog) -and (Select-String -LiteralPath $kdLog -Pattern '^ELISH_VM_KD_ARMED\s*$' -Quiet)) { break }
        if ((Get-Date) -ge $deadline) { throw 'Guest debugger was not armed.' }
        Start-Sleep -Seconds 3
    } while ($true)
    Copy-VMFile -VM $vm -FileSource Host -SourcePath (Join-Path $PSScriptRoot 'guest-kd-init.kd') -DestinationPath 'C:\ElishGuestSmoke\trace-ready' -CreateFullPath
    Write-Host 'GUEST_TRACE_GATE_SENT'
} catch {
    Write-Host "GUEST_COPY_ERROR=$($_.Exception.Message)"
    throw
} finally {
    Stop-Transcript | Out-Null
}
