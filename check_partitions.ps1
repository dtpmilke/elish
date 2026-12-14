$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
& $Adb shell "su -c 'ls -l /dev/block/by-name/'" | Select-String 'esp|win|boot'
