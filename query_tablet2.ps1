$remoteScript = @'
Write-Host "=== Media devices ==="
Get-PnpDevice -Class Media | Format-Table Status, InstanceId, FriendlyName -AutoSize

Write-Host "=== ADSP / AUD devices ==="
Get-PnpDevice | Where-Object { $_.InstanceId -like "*ADSP*" -or $_.InstanceId -like "*AUD*" } | Format-Table Status, InstanceId, FriendlyName -AutoSize

Write-Host "=== Driver details for elishwav ==="
Get-WmiObject Win32_SystemDriver | Where-Object { $_.Name -like "*elish*" -or $_.Name -like "*adsp*" -or $_.Name -like "*aud*" } | Select-Object Name, DisplayName, State, Status, PathName | Format-Table -AutoSize
'@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($remoteScript))
ssh -i C:/elish-pc/secrets/elish_ed25519 -o StrictHostKeyChecking=no user@192.0.2.1 "powershell -NoProfile -EncodedCommand $b64"
