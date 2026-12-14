$taskScript = @'
$pages = @('ms-settings:display', 'ms-settings:about', 'ms-settings:colors')
$results = [ordered]@{}

foreach ($pg in $pages) {
    Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    Start-Process $pg
    for ($i = 0; $i -lt 30; $i++) {
        $p = Get-Process SystemSettings -ErrorAction SilentlyContinue
        if ($p -and $p.MainWindowHandle -ne 0) { break }
        Start-Sleep -Milliseconds 100
    }
    $sw.Stop()
    $results[$pg] = "$($sw.ElapsedMilliseconds) ms"
    Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
}

$results | ConvertTo-Json | Set-Content 'C:\elish\subpages_res.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\run_subpages.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\run_subpages.ps1'
Register-ScheduledTask -TaskName 'elish-subpages' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-subpages'

for ($i=0; $i -lt 40; $i++) {
    if (Test-Path 'C:\elish\subpages_res.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-subpages' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\run_subpages.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\subpages_res.json') {
    Get-Content 'C:\elish\subpages_res.json'
} else {
    Write-Host "SUBPAGES_TIMEOUT"
}
