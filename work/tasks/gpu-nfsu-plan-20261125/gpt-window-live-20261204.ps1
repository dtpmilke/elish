$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$tag = 'elish-verify-chatgpt-' + [Guid]::NewGuid().ToString('N')
$output = "C:\Games\$tag.json"
$body = @"
Get-Process -Name ChatGPT,Codex -ErrorAction SilentlyContinue |
    Where-Object MainWindowHandle -ne 0 |
    Select-Object ProcessName,Id,SessionId,MainWindowTitle |
    ConvertTo-Json -Compress |
    Set-Content -LiteralPath '$output' -Encoding UTF8
if (!(Test-Path -LiteralPath '$output')) { '[]' | Set-Content -LiteralPath '$output' -Encoding UTF8 }
"@
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded"
$principal = New-ScheduledTaskPrincipal -UserId "$env:COMPUTERNAME\user" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$registered = $false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 28 -and !(Test-Path -LiteralPath $output); $i++) { Start-Sleep -Milliseconds 250 }
    if (Test-Path -LiteralPath $output) { Get-Content -LiteralPath $output -Raw } else { 'CHATGPT_WINDOW_QUERY_TIMEOUT' }
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
    if (Test-Path -LiteralPath $output) { Remove-Item -LiteralPath $output }
}
