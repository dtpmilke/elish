$ErrorActionPreference = 'Continue'
$tn = 'ElishCleanInstall'
$script = 'C:\elish-pc\work\tasks\clean-install-20261206\apply-clean.ps1'
$log = 'C:\elish-pc\work\tasks\clean-install-20261206\start-install.log'
try {
    "START $(Get-Date -Format o)" | Set-Content -LiteralPath $log -Encoding UTF8
    schtasks.exe /Delete /TN $tn /F 2>&1 | Out-File -LiteralPath $log -Append -Encoding UTF8
    schtasks.exe /Create /TN $tn /TR 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\tasks\clean-install-20261206\apply-clean.ps1' /SC ONCE /ST 23:59 /RU SYSTEM /F 2>&1 | Out-File -LiteralPath $log -Append -Encoding UTF8
    if ($LASTEXITCODE -ne 0) { throw "CREATE_TASK_FAILED rc=$LASTEXITCODE" }
    schtasks.exe /Run /TN $tn 2>&1 | Out-File -LiteralPath $log -Append -Encoding UTF8
    if ($LASTEXITCODE -ne 0) { throw "RUN_TASK_FAILED rc=$LASTEXITCODE" }
    'INSTALL_TASK_STARTED' | Tee-Object -FilePath $log -Append
}
catch {
    $_ | Out-File -LiteralPath $log -Append -Encoding UTF8
    exit 1
}
