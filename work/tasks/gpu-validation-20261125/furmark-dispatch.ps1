param([ValidateSet('caps','gl','vk')][string]$Mode)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$root='C:\Games\GPU-validation-20261125'
$name="elish-furmark-20261125-$Mode"
$out="$root\furmark-$Mode"
if (Test-Path -LiteralPath $out) { throw 'FurMark job directory already exists' }
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'FurMark task already exists' }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $root\furmark.ps1 -Mode $Mode"
$owner = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Principal $owner -Action $act -Settings $settings | Out-Null
try {
    Start-ScheduledTask -TaskName $name
    $deadline=(Get-Date).AddSeconds(90)
    do {
        if (Test-Path -LiteralPath "$out\result.done") { Get-Content -LiteralPath "$out\result.done"; return }
        Start-Sleep -Milliseconds 400
    } while ((Get-Date) -lt $deadline)
    throw 'FurMark job timed out'
} finally { Unregister-ScheduledTask -TaskName $name -Confirm:$false }
