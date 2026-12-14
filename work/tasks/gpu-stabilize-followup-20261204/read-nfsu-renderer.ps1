$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$path = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$games = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object ExecutablePath -eq $path)
foreach ($game in $games) {
    'GAME_PID={0} PARENT={1} START={2:o} SESSION={3}' -f $game.ProcessId, $game.ParentProcessId, $game.CreationDate, $game.SessionId
    Get-Process -Id $game.ProcessId -Module -ErrorAction Continue |
        Where-Object ModuleName -match '^(?:d3d|dxgi|qcdx|dgvoodoo|opengl|vulkan)' |
        ForEach-Object { 'RENDER_MODULE={0} PATH={1}' -f $_.ModuleName, $_.FileName }
}
if (!$games) { 'NFSU_NO_ACTIVE_PROCESS' }

Get-WinEvent -FilterHashtable @{ LogName='Application'; ProviderName='Application Error'; Id=1000; StartTime=(Get-Date).AddMinutes(-20) } -ErrorAction SilentlyContinue |
    Where-Object { $_.Properties.Count -gt 9 -and ([string]$_.Properties[0].Value) -ieq 'Speed.exe' } |
    Select-Object -First 8 | ForEach-Object {
        $p = $_.Properties
        'NFSU_APPERROR={0:o} MODULE={1} EXCEPTION={2} OFFSET={3} PID={4}' -f $_.TimeCreated,$p[3].Value,$p[6].Value,$p[7].Value,$p[8].Value
    }
