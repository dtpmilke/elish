$ErrorActionPreference = 'Stop'
$games = @(Get-Process -Name Speed -ErrorAction Stop)
if ($games.Count -ne 1) { throw 'Expected one NFSU process' }
$shell = New-Object -ComObject WScript.Shell
[void]$shell.AppActivate($games[0].Id)
Start-Sleep -Milliseconds 500
$shell.SendKeys('{ENTER}')
Start-Sleep -Milliseconds 150
Write-Output ("NFSU_ENTER_SENT PID={0}" -f $games[0].Id)
