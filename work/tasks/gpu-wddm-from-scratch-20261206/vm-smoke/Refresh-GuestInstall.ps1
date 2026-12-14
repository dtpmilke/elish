#Requires -RunAsAdministrator
param([switch]$Signal)
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64' -or $vm.State -ne 'Running') {
    throw 'Unexpected lab VM state.'
}
Start-Transcript -Path (Join-Path $PSScriptRoot 'guest-refresh.log') -Append | Out-Null
try {
    if ($Signal) {
        $kdLog = Join-Path $PSScriptRoot 'kd-console-smoke.log'
        if (-not (Select-String -LiteralPath $kdLog -Pattern '^ELISH_VM_KD_ARMED\s*$' -Quiet)) {
            throw 'Guest KD trace is not armed.'
        }
        $deadline = (Get-Date).AddMinutes(2)
        do {
            try {
                Copy-VMFile -VM $vm -FileSource Host -SourcePath (Join-Path $PSScriptRoot 'guest-kd-init.kd') -DestinationPath 'C:\ElishGuestSmoke\trace-ready' -CreateFullPath -Force
                Write-Host 'GUEST_TRACE_GATE_SENT'
                return
            } catch {
                if ((Get-Date) -ge $deadline) { throw }
                Start-Sleep -Seconds 4
            }
        } while ($true)
    }
    Copy-VMFile -VM $vm -SourcePath (Join-Path $PSScriptRoot 'Guest-Install.ps1') -DestinationPath 'C:\ElishGuestSmoke\Guest-Install.ps1' -FileSource Host -Force
    Write-Host 'GUEST_SCRIPT_UPDATED'
} finally {
    Stop-Transcript | Out-Null
}
