$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$stage='C:\Games\NFSU-install-20261125'
$game='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$zipPath=Join-Path $stage 'NFSUnderground.WidescreenFix.zip'
if (Get-Process -Name speed -ErrorAction SilentlyContinue) { throw 'NFS is running' }
if ((Get-FileHash -LiteralPath $zipPath).Hash -ne 'C4EA2A23CAA5F34F52AFD35A8A1E4DA58A439EAFE45DC605CEAA6685FC7E69B9') {
    throw 'Unexpected Widescreen ZIP'
}
$scripts=Join-Path $game 'scripts'
foreach ($dir in $game,$scripts) {
    if (Test-Path -LiteralPath $dir) {
        $item=Get-Item -LiteralPath $dir -Force
        if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected directory: $dir" }
    }
}
$files=@('dinput8.dll','scripts/NFSUnderground.WidescreenFix.asi','scripts/NFSUnderground.WidescreenFix.dat',
    'scripts/NFSUnderground.WidescreenFix.ini','scripts/NFSUnderground.WidescreenFix.tpk')
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead($zipPath)
$ready=@()
try {
    foreach ($relative in $files) {
        $entry=$zip.GetEntry($relative)
        if (-not $entry -or $entry.Length -le 0) { throw "Missing ZIP entry: $relative" }
        $in=$entry.Open()
        $h=[Security.Cryptography.SHA256]::Create()
        try { $hash=[BitConverter]::ToString($h.ComputeHash($in)).Replace('-','') } finally { $in.Dispose(); $h.Dispose() }
        $dest=Join-Path $game ($relative.Replace('/','\'))
        $exists=Test-Path -LiteralPath $dest
        if ($exists) {
            $item=Get-Item -LiteralPath $dest -Force
            if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                (Get-FileHash -LiteralPath $dest).Hash -ne $hash) { throw "Existing mod overlap: $relative" }
        }
        $ready+=[pscustomobject]@{Path=$dest; Entry=$entry; Relative=$relative; Hash=$hash; Exists=$exists}
    }
    if (-not (Test-Path -LiteralPath $scripts)) { New-Item -ItemType Directory -Path $scripts | Out-Null }
    foreach ($item in $ready) {
        if (-not $item.Exists) { [IO.Compression.ZipFileExtensions]::ExtractToFile($item.Entry,$item.Path,$false) }
        if ((Get-FileHash -LiteralPath $item.Path).Hash -ne $item.Hash) { throw "File verification failed: $($item.Relative)" }
        "WIDESCREEN_FILE $($item.Relative) $($item.Hash) PREEXISTED=$($item.Exists)"
    }
    'WIDESCREEN_OK FILES=5 NOT_LAUNCHED'
} finally { $zip.Dispose() }
