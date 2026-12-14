cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence'
Write-VolumeCache -DriveLetter C; Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /s /t 45 /c "to fastboot S3"
'poweroff in 45s'
