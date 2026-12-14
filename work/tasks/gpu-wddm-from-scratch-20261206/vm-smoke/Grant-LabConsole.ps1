#Requires -RunAsAdministrator
param([switch]$Restore)
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64') { throw 'Unexpected VM.' }
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
Start-Transcript -Path (Join-Path $PSScriptRoot 'console-access.log') -Append | Out-Null
try {
    if ($Restore) {
        Revoke-VMConnectAccess -VMId $vm.Id -UserName $identity -ErrorAction SilentlyContinue
        Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\vmconnect.exe') -ArgumentList @('localhost', $vm.Name) -WindowStyle Normal
        return
    }
    Grant-VMConnectAccess -VMId $vm.Id -UserName $identity -Passthru
    $console = @(Get-Process -Name vmconnect -ErrorAction SilentlyContinue | Where-Object {
        $_.MainWindowTitle -like 'Elish-A6xx-Smoke-x64*'
    })
    if ($console.Count -eq 1) {
        $console[0].CloseMainWindow()
    }
} finally {
    Stop-Transcript | Out-Null
}
