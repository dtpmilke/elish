# profile_settings_launch.ps1
$taskScript = @'
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$p = Start-Process "ms-settings:" -PassThru

$samples = @()
for ($i=0; $i -lt 12; $i++) {
    Start-Sleep -Milliseconds 500
    $top = Get-Process | Where-Object { $_.CPU -gt 0.5 } | Sort-Object CPU -Descending | Select-Object -First 5 Name, CPU, WorkingSet64
    $samples += [PSCustomObject]@{
        Elapsed_ms = $sw.ElapsedMilliseconds
        Top = $top
    }
    if ((Get-Process SystemSettings -ErrorAction SilentlyContinue).MainWindowHandle -ne 0) {
        break
    }
}
$sw.Stop()
Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue

[PSCustomObject]@{
    Total_ms = $sw.ElapsedMilliseconds
    Samples = $samples
} | ConvertTo-Json -Depth 5 | Set-Content 'C:\elish\settings_profile.json'
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\do_profile.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\do_profile.ps1'
Register-ScheduledTask -TaskName 'elish-profile-set' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-profile-set'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\settings_profile.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-profile-set' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\do_profile.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\settings_profile.json') {
    Get-Content 'C:\elish\settings_profile.json'
}
