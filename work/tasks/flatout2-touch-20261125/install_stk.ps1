$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path 'C:\Games\_dl' | Out-Null
$dl = 'C:\Games\_dl\stk-1.5-arm64.exe'
$url = 'https://github.com/supertuxkart/stk-code/releases/download/1.5/SuperTuxKart-1.5-installer-aarch64.exe'

$sw = [Diagnostics.Stopwatch]::StartNew()
& curl.exe -sSL --fail --retry 3 -o $dl $url
$sw.Stop()
$len = (Get-Item $dl).Length
Write-Output ("Downloaded bytes={0} ({1:N1} MB) in {2:N1}s" -f $len, ($len/1MB), $sw.Elapsed.TotalSeconds)

# Detect installer type (NSIS vs Inno) without loading 752 MB into RAM
$fs0 = [System.IO.File]::OpenRead($dl)
$buf = New-Object byte[] 262144
$nr = $fs0.Read($buf, 0, $buf.Length)
$fs0.Close()
$txt = [System.Text.Encoding]::ASCII.GetString($buf, 0, $nr)
$isNsis = $txt -match 'Nullsoft'
$isInno = $txt -match 'Inno Setup'
Write-Output "Installer probe: isNsis=$isNsis isInno=$isInno"

$dest = 'C:\Games\SuperTuxKart'
Remove-Item $dest -Recurse -Force -ErrorAction SilentlyContinue
if ($isNsis) {
    # NSIS requires /D=path to be the last parameter without quotes
    $p = Start-Process -FilePath $dl -ArgumentList @('/S', "/D=$dest") -Wait -PassThru
    Write-Output "NSIS ExitCode=$($p.ExitCode)"
} elseif ($isInno) {
    $p = Start-Process -FilePath $dl -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=$dest") -Wait -PassThru
    Write-Output "Inno ExitCode=$($p.ExitCode)"
} else {
    throw "Unknown installer type; keeping $dl"
}

Get-ChildItem $dest -ErrorAction SilentlyContinue | Select-Object -First 30 Name, Length | Format-Table -AutoSize | Out-String | Write-Output
$exe = Get-ChildItem $dest -Filter '*supertuxkart*.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
if ($exe) {
    $fs = [System.IO.File]::OpenRead($exe.FullName)
    $br = New-Object System.IO.BinaryReader($fs)
    $fs.Position = 0x3C; $peOff = $br.ReadInt32()
    $fs.Position = $peOff + 4; $mach = $br.ReadUInt16()
    $fs.Close()
    Write-Output ("Found EXE: {0} Machine=0x{1:X4}" -f $exe.FullName, $mach)
}
Remove-Item 'C:\Games\_dl' -Recurse -Force -ErrorAction SilentlyContinue
Get-PSDrive C | Select-Object @{N='FreeGB';E={[math]::Round($_.Free/1GB,2)}} | Out-String | Write-Output
