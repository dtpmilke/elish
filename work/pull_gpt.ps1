$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
& $Adb shell "su -c 'dd if=/dev/block/sda of=/data/local/tmp/sda_gpt.bin bs=4096 count=8'"
& $Adb pull /data/local/tmp/sda_gpt.bin C:\elish-pc\work\sda_gpt.bin
