#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$vm = Get-VM -Id 'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64' -or (Get-VMComPort -VM $vm -Number 1).Path -ne '\\.\pipe\ElishA6xxSmoke') {
    throw 'VM or COM pipe mismatch.'
}
$old = @(Get-CimInstance Win32_Process -Filter "Name='kd.exe'" | Where-Object {
    $_.CommandLine -like '*port=\\.\pipe\ElishA6xxSmoke,*' -and $_.CommandLine -like '*kd-console-smoke.log*'
})
if ($old.Count -gt 1) { throw 'Multiple lab debuggers found.' }
if ($old.Count -eq 1) { Stop-Process -Id $old[0].ProcessId }
$kd = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\Debuggers\x64\kd.exe'
$init = Join-Path $PSScriptRoot 'kd-recover.kd'
$log = Join-Path $PSScriptRoot 'kd-recovered-smoke.log'
$command = '-bonc -k com:pipe,port=\\.\pipe\ElishA6xxSmoke,resets=0,reconnect -logou "{0}" -cf "{1}"' -f $log,$init
Start-Process -FilePath $kd -ArgumentList $command -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot 'kd-recovery-stdout.log') -RedirectStandardError (Join-Path $PSScriptRoot 'kd-recovery-stderr.log')
