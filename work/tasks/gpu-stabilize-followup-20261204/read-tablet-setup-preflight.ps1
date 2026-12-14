$ci = Get-ComputerInfo -Property WindowsProductName,WindowsVersion,OsBuildNumber,OsArchitecture
$lang = Get-WinSystemLocale
$user = Get-WinUserLanguageList
[pscustomobject]@{
    Product = $ci.WindowsProductName
    Version = $ci.WindowsVersion
    Build = $ci.OsBuildNumber
    Architecture = $ci.OsArchitecture
    SystemLocale = $lang.Name
    UserLanguages = (($user | ForEach-Object LanguageTag) -join ',')
    FreeBytes = (Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").FreeSpace
}
