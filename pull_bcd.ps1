$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
& $Adb pull /mnt/esp/EFI/Microsoft/Boot/BCD C:\elish-pc\work\BCD_pulled
& $Adb pull /mnt/esp/EFI/Microsoft/Boot/BOOTSTAT.DAT C:\elish-pc\work\BOOTSTAT.DAT
& $Adb pull /mnt/esp/EFI/Microsoft/Boot/BCD.pre-bootseq C:\elish-pc\work\BCD_pre_bootseq
