param(
    [string]$AdbPath,
    [ValidateSet('2.0', '2.2')]
    [string]$Version = '2.0',
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$serial = 'ELISH_SERIAL'
$package = 'ru.elish.slotdiag'
$release = @{
    '2.0' = @{
        File = 'elish-slot-diagnostic.apk'
        VersionCode = 2
        Hash = '76A3DC874D37944F29810330225B6CED866D18A939C7AED2A5117C61E272D1D8'
    }
    '2.2' = @{
        File = 'elish-slot-diagnostic-2.2.apk'
        VersionCode = 4
        Hash = '58EF2C32E2AEEEEC4EC2CDC664BED721D8E3839CD6E07B6C2165AFA6F52A150C'
    }
}[$Version]
$apk = Join-Path (Join-Path $PSScriptRoot 'out') $release.File

if (-not $AdbPath) {
    $profilePath = [Environment]::GetFolderPath('UserProfile')
    $AdbPath = Join-Path $profilePath 'AppData/Local/Android/Sdk/platform-tools/adb.exe'
}
if (-not (Test-Path -LiteralPath $AdbPath -PathType Leaf)) {
    throw 'Не найден adb. Передайте путь к adb.exe через -AdbPath.'
}
if ((Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash -cne $release.Hash) {
    throw 'Хеш диагностического APK не совпал.'
}
"APK_SHA256_OK=$($release.Hash)"
if ($CheckOnly) { return }

function Invoke-TabletAdb {
    $output = & $AdbPath -s $serial @args
    if ($LASTEXITCODE -ne 0) {
        throw "ADB завершился с кодом $LASTEXITCODE. $($output -join ' ')"
    }
    ($output -join "`n").Trim()
}

if ((Invoke-TabletAdb get-state) -cne 'device' -or
    (Invoke-TabletAdb shell getprop ro.product.device) -cne 'elish' -or
    (Invoke-TabletAdb shell getprop ro.serialno) -cne $serial -or
    (Invoke-TabletAdb shell getprop sys.boot_completed) -cne '1') {
    throw 'Установка требует полностью загруженного Android на elish / ELISH_SERIAL.'
}
"ANDROID_READY=$serial"

$install = Invoke-TabletAdb install -r $apk
if ($install -cnotmatch '(?m)^Success\s*$') {
    throw "Установка не подтверждена. $install"
}
$installed = Invoke-TabletAdb shell dumpsys package $package
if ($installed -cnotmatch ('(?m)^\s*versionCode=' + $release.VersionCode + '\b') -or
    $installed -cnotmatch ('(?m)^\s*versionName=' + [regex]::Escape($Version) + '\s*$')) {
    throw 'Установленная версия диагностического APK не подтверждена.'
}
"DIAGNOSTIC_INSTALLED=$package/$Version"

$opened = Invoke-TabletAdb shell am start -W -n "$package/.MainActivity"
if ($opened -cnotmatch '(?m)^Status: ok\s*$') {
    throw "APK установлен. Открытие приложения не подтверждено. $opened"
}
"DIAGNOSTIC_OPENED=$package"
