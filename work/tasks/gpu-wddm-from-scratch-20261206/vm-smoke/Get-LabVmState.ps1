#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64' -or (Get-VMComPort -VM $vm -Number 1).Path -ne '\\.\pipe\ElishA6xxSmoke') {
    throw 'Unexpected VM or debug pipe.'
}
$result = [ordered]@{
    Time = (Get-Date).ToString('o')
    State = [string]$vm.State
    Status = $vm.Status
    Heartbeat = [string]$vm.Heartbeat
    CPUUsage = $vm.CPUUsage
    Uptime = [string]$vm.Uptime
}
$result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'lab-vm-state.json')
