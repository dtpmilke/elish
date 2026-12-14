param([switch]$ValidateOnly)
$ErrorActionPreference='Stop'
$script='C:\elish-pc\work\tasks\bcd-local-fix-20261108\prepare.ps1'
$tokens=$null; $errors=$null
[void][System.Management.Automation.Language.Parser]::ParseFile($script,[ref]$tokens,[ref]$errors)
if ($errors.Count -gt 0) { $errors | Out-String | Write-Output; exit 2 }
Write-Output 'POWERSHELL SYNTAX OK'
if ($ValidateOnly) { exit 0 }
$p=Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Verb RunAs -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$script) -PassThru
Write-Output "ELEVATED PID=$($p.Id)"
if (-not $p.WaitForExit(120000)) { Write-Output 'STILL RUNNING; DO NOT RESTART'; exit 3 }
$p.Refresh()
Write-Output "ELEVATED EXIT=$($p.ExitCode)"
if ($p.ExitCode -ne 0) { exit 1 }
