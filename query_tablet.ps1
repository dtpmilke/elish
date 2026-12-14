$remoteScript = @'
Get-PnpDevice | Where-Object { 
    $_.FriendlyName -match 'audio|sound|adsp|qualcomm|cirrus|elish' -or 
    $_.Class -in @('Media', 'AudioEndpoint', 'Extension') -or
    $_.HardwareID -match 'QCOM25|CS35'
} | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
'@
$b64 = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($remoteScript))
ssh -i C:/elish-pc/secrets/elish_ed25519 -o StrictHostKeyChecking=no user@192.0.2.1 "powershell -NoProfile -EncodedCommand $b64"
