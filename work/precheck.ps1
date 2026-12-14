$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$Fastboot = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
$Img = "C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3.img"

[PSCustomObject]@{
    AdbExists = Test-Path $Adb
    FastbootExists = Test-Path $Fastboot
    ImgExists = Test-Path $Img
    AdbVersion = (& $Adb --version 2>&1 | Select-Object -First 1)
    FastbootVersion = (& $Fastboot --version 2>&1 | Select-Object -First 1)
} | ConvertTo-Json
