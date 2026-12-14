$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Unexpected host or account' }
$appId = 'OpenAI.Codex_2p2nqsd0c76g0!App'
if (!(Get-StartApps | Where-Object AppID -eq $appId)) { throw 'ChatGPT app ID not registered for this user' }
$console = @(Get-Process explorer -ErrorAction Stop | Where-Object SessionId -ne 0 | Select-Object -ExpandProperty SessionId -Unique)
if ($console.Count -ne 1) { throw 'Could not identify one interactive Explorer session' }
$tag = 'elish-open-chatgpt-' + [Guid]::NewGuid().ToString('N')
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\explorer.exe" -Argument "shell:AppsFolder\$appId"
$principal = New-ScheduledTaskPrincipal -UserId "$env:COMPUTERNAME\user" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 1)
$registered = $false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 24; $i++) {
        $appProcesses = @(Get-Process -Name ChatGPT,Codex -ErrorAction SilentlyContinue | Where-Object { $_.SessionId -eq $console[0] -and $_.MainWindowHandle -ne 0 })
        if ($appProcesses) {
            $appProcesses | Select-Object ProcessName,Id,SessionId,MainWindowTitle | Format-Table -AutoSize
            'CHATGPT_WINDOW_OPEN'
            break
        }
        Start-Sleep -Milliseconds 500
    }
    if (!$appProcesses) {
        $info = Get-ScheduledTaskInfo -TaskName $tag
        "CHATGPT_ACTIVATION_REQUESTED TASK_RESULT=$($info.LastTaskResult)"
        Get-Process -Name ChatGPT,Codex -ErrorAction SilentlyContinue | Where-Object SessionId -eq $console[0] | Select-Object ProcessName,Id,SessionId,MainWindowTitle | Format-Table -AutoSize
    }
} finally {
    if ($registered) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
}
