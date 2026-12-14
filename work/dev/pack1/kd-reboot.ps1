cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
Write-VolumeCache -DriveLetter C; Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /r /t 3 /c "qcpep LPM dev copy, kd"
'reboot issued'
