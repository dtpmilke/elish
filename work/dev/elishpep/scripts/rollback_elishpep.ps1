<#
.SYNOPSIS
    Rolls back elishpep on the tablet over SSH and restores elishtsens ThermCtl = 1.

.DESCRIPTION
    Connects to the tablet via SSH and:
      1. Disables elishpep service (Start = 4).
      2. Sets elishpep\Parameters\RegisterAsPep = 0.
      3. Restores elishtsens\ThermCtl = 1.
      4. Verifies all updated registry values (and confirms qcpep EnableProcessorManagement == 0).
      5. Does NOT auto-reboot unless -Reboot is explicitly specified.

.EXAMPLE
    .\rollback_elishpep.ps1
#>
[CmdletBinding()]
param(
    [string]$HostAddr     = 'user@192.0.2.1',
    [string]$IdentityFile = 'C:\elish-pc\secrets\elish_ed25519',
    [switch]$Reboot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$sshOpts = @('-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=NUL')
if (-not [string]::IsNullOrWhiteSpace($IdentityFile) -and (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
    $sshOpts = @('-i', $IdentityFile) + $sshOpts
}

function Invoke-RemotePowerShell {
    param(
        [Parameter(Mandatory)][string]$Target,
        [Parameter(Mandatory)][string]$ScriptText
    )
    $bytes = [System.Text.Encoding]::Unicode.GetBytes($ScriptText)
    $b64   = [Convert]::ToBase64String($bytes)
    & ssh @sshOpts $Target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $b64"
    if ($LASTEXITCODE -ne 0) {
        throw "Remote PowerShell command failed on $Target (exit code $LASTEXITCODE)."
    }
}

Write-Host "=== Rolling back elishpep on $HostAddr ===" -ForegroundColor Yellow

$remoteRollback = @'
$ErrorActionPreference = 'Stop'

$elishpepSvc    = 'HKLM\SYSTEM\CurrentControlSet\Services\elishpep'
$elishpepParams = "$elishpepSvc\Parameters"
$tsensSvc       = 'HKLM\SYSTEM\CurrentControlSet\Services\elishtsens'

# 1. Disable elishpep (Start = 4) and set RegisterAsPep = 0
if (Test-Path "Registry::$elishpepSvc") {
    & sc.exe config elishpep start= disabled | Out-Null
    & reg.exe add $elishpepSvc    /v Start         /t REG_DWORD /d 4 /f | Out-Null
    & reg.exe add $elishpepParams /v RegisterAsPep /t REG_DWORD /d 0 /f | Out-Null
    Write-Host "Set elishpep Start = 4 (Disabled) and RegisterAsPep = 0"
} else {
    Write-Host "Note: $elishpepSvc not present"
}

# 2. Restore elishtsens ThermCtl = 1
if (Test-Path "Registry::$tsensSvc") {
    & reg.exe add $tsensSvc /v ThermCtl /t REG_DWORD /d 1 /f | Out-Null
    Write-Host "Restored elishtsens ThermCtl = 1"
} else {
    Write-Host "Warning: $tsensSvc not present"
}

# 3. Verify changes
Write-Host "`n--- Verification ---"
$pepStart  = (Get-ItemProperty -Path "Registry::$elishpepSvc"    -Name 'Start'         -ErrorAction SilentlyContinue).Start
$pepReg    = (Get-ItemProperty -Path "Registry::$elishpepParams" -Name 'RegisterAsPep' -ErrorAction SilentlyContinue).RegisterAsPep
$tsensCtl  = (Get-ItemProperty -Path "Registry::$tsensSvc"       -Name 'ThermCtl'      -ErrorAction SilentlyContinue).ThermCtl
$qcpepEpm  = (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' -Name 'EnableProcessorManagement' -ErrorAction SilentlyContinue).EnableProcessorManagement

Write-Host ("elishpep   Start                     = {0} (expect 4)" -f $pepStart)
Write-Host ("elishpep   Parameters\RegisterAsPep  = {0} (expect 0)" -f $pepReg)
Write-Host ("elishtsens ThermCtl                  = {0} (expect 1)" -f $tsensCtl)
Write-Host ("qcpep      EnableProcessorManagement = {0} (expect 0)" -f $qcpepEpm)

if ((Test-Path "Registry::$elishpepSvc") -and ([int]$pepStart -ne 4 -or [int]$pepReg -ne 0)) {
    throw "Rollback verification failed for elishpep!"
}
if ((Test-Path "Registry::$tsensSvc") -and ([int]$tsensCtl -ne 1)) {
    throw "Rollback verification failed for elishtsens ThermCtl!"
}
Write-Host "Rollback verification PASSED."
'@

Invoke-RemotePowerShell -Target $HostAddr -ScriptText $remoteRollback

if ($Reboot) {
    Write-Host "Reboot switch specified: rebooting $HostAddr in 5 seconds..." -ForegroundColor Yellow
    Invoke-RemotePowerShell -Target $HostAddr -ScriptText 'shutdown.exe /r /t 5 /c "elishpep rollback reboot"'
} else {
    Write-Host "Rollback complete (auto-reboot NOT requested). Reboot the tablet for changes to take effect." -ForegroundColor Green
}
