$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$stage='C:\Games\NFSU-install-20261125'
$game='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$scripts=Join-Path $game 'scripts'
if (Get-Process -Name speed -ErrorAction SilentlyContinue) { throw 'NFS is running' }
foreach ($dir in $stage,$game,$scripts) {
    $item=Get-Item -LiteralPath $dir -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected directory: $dir" }
}
if ((Get-FileHash -LiteralPath "$game\dinput8.dll").Hash -ne 'D5A059AA467A7A7127C8F6169F79FA63FF0F55986EE9EB2FD9A281BEBF2AA2E6') { throw 'Widescreen ASI loader differs' }
$packages=@(
    @{Name='NFSU.ExOpts.v3.0.1.1337.zip';Sha='37807F62E05F2E433F46379D19EE09B5F03EA5E0679219D54654E7FC33915DCA';
      Entries=@('scripts/NFSUExtraOptions.asi','scripts/NFSUExtraOptionsSettings.ini')},
    @{Name='novisualrep-v11.zip';Sha='E67484520D1C7468DB2B8E628BA274360CA4BFF2032B957EED51C0A5B7821C93';
      Entries=@('novisualrep.asi')}
)
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archives=@()
$items=@()
try {
    foreach ($package in $packages) {
        $path=Join-Path $stage $package.Name
        if ((Get-FileHash -LiteralPath $path).Hash -ne $package.Sha) { throw "Wrong archive: $($package.Name)" }
        $zip=[IO.Compression.ZipFile]::OpenRead($path)
        $archives+=$zip
        foreach ($relative in $package.Entries) {
            $e=$zip.GetEntry($relative)
            if (-not $e -or $e.Length -le 0) { throw "Missing ZIP entry: $relative" }
            $dest=Join-Path $scripts $e.Name
            $stream=$e.Open()
            $sha=[Security.Cryptography.SHA256]::Create()
            try { $hash=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
            finally { $stream.Dispose(); $sha.Dispose() }
            $exists=Test-Path -LiteralPath $dest
            if ($exists) {
                $existing=Get-Item -LiteralPath $dest -Force
                if ($existing.PSIsContainer -or ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                    (Get-FileHash -LiteralPath $dest).Hash -ne $hash) { throw "Existing mod overlap: $($e.Name)" }
            }
            $items+=[pscustomobject]@{ Entry=$e; Path=$dest; SHA=$hash; Exists=$exists }
        }
    }
    foreach ($item in $items) {
        if (-not $item.Exists) { [IO.Compression.ZipFileExtensions]::ExtractToFile($item.Entry,$item.Path,$false) }
        if ((Get-FileHash -LiteralPath $item.Path).Hash -ne $item.SHA) { throw "Readback failed: $($item.Entry.Name)" }
        "ADDON_FILE=$($item.Entry.Name) SHA256=$($item.SHA) PREEXISTED=$($item.Exists)"
    }
    'ADDONS_INSTALLED FILES=3 LOADER_UNCHANGED NOT_LAUNCHED'
} finally {
    foreach ($archive in $archives) { $archive.Dispose() }
}
