param([string]$Run,[string]$Step,[string]$Action,[string]$Keys)
$ErrorActionPreference = 'Stop'
$stage = 'C:\Games\FO2-warp-20261125'
$task = 'elish-fo2-warp-20261125'
$artifact = Join-Path (Join-Path $stage $Run) "$Step.done"
if (Test-Path -LiteralPath $artifact) { throw 'Step already exists' }
if ((Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue).State -eq 'Running') { throw 'An interactive action is running' }
$cmd = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $stage\ui.ps1 -Run $Run -Step $Step -Action $Action"
if ($Keys) { $cmd += " -Keys $Keys" }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $cmd
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $task -Action $act -Principal $pr -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $task
$deadline = (Get-Date).AddSeconds(180)
do {
    Start-Sleep -Milliseconds 250
    if (Test-Path -LiteralPath $artifact) {
        Get-Content -LiteralPath $artifact
        exit
    }
} while ((Get-Date) -lt $deadline)
Get-ScheduledTaskInfo -TaskName $task | Format-List
throw 'Interactive action timed out'
