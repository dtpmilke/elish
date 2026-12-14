param(
    [string]$SdkPath = $env:ANDROID_HOME,
    [string]$JdkPath = $env:JAVA_HOME
)

$ErrorActionPreference = 'Stop'
if (-not $SdkPath) {
    $profilePath = [Environment]::GetFolderPath('UserProfile')
    $SdkPath = Join-Path $profilePath 'AppData/Local/Android/Sdk'
}
if (-not $JdkPath) {
    $JdkPath = 'C:/Program Files/Eclipse Adoptium/jdk-21.0.12.101-hotspot'
}
$tools = Join-Path $SdkPath 'build-tools/34.0.0'
$androidJar = Join-Path $SdkPath 'platforms/android-34/android.jar'
$build = Join-Path $PSScriptRoot 'build'
$output = Join-Path $PSScriptRoot 'out'
$base = Join-Path $build 'base.apk'
$artifact = Join-Path $output 'elish-slot-diagnostic-2.2-unsigned.apk'
$manifest = Join-Path $PSScriptRoot 'AndroidManifest.xml'
$assets = Join-Path $PSScriptRoot 'assets'
$source = Join-Path $PSScriptRoot 'MainActivity.java'
$javac = Join-Path $JdkPath 'bin/javac.exe'

New-Item -ItemType Directory -Force -Path $build, $output | Out-Null
& "$tools/aapt2.exe" link -o $base -I $androidJar --manifest $manifest -A $assets
if ($LASTEXITCODE -ne 0) { throw 'aapt2 link failed.' }

& $javac -g:none -encoding UTF-8 --release 8 -classpath $androidJar -d $build $source
if ($LASTEXITCODE -ne 0) { throw 'javac failed.' }

$previousJavaHome = $env:JAVA_HOME
try {
    $env:JAVA_HOME = $JdkPath
    & "$tools/d8.bat" --min-api 30 --lib $androidJar --output $build "$build/ru/elish/slotdiag/MainActivity.class"
    if ($LASTEXITCODE -ne 0) { throw 'd8 failed.' }
} finally {
    $env:JAVA_HOME = $previousJavaHome
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$apk = [IO.Compression.ZipFile]::Open($base, 'Update')
try {
    [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($apk, "$build/classes.dex", 'classes.dex')
} finally {
    $apk.Dispose()
}

& "$tools/zipalign.exe" -f -p 4 $base $artifact
if ($LASTEXITCODE -ne 0) { throw 'zipalign failed.' }
& "$tools/zipalign.exe" -c -p 4 $artifact
if ($LASTEXITCODE -ne 0) { throw 'APK alignment verification failed.' }
Get-FileHash -LiteralPath $artifact -Algorithm SHA256

