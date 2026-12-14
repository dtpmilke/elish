$ErrorActionPreference = 'Stop'
$template = Join-Path $PSScriptRoot '../../dgVoodoo.conf'
$bytes = [IO.File]::ReadAllBytes($template)
$encoding = [Text.Encoding]::GetEncoding(28591)
$text = $encoding.GetString($bytes)
$rx = [regex]'(?m)^([ \t]*OutputAPI[ \t]*=[ \t]*)bestavailable(?=\r?$)'
if ($rx.Matches($text).Count -ne 1) { throw 'Expected exactly one default OutputAPI setting' }
$out = $encoding.GetBytes($rx.Replace($text,'${1}d3d11warp'))
$sha = [Security.Cryptography.SHA256]::Create()
try { $hash = [BitConverter]::ToString($sha.ComputeHash($out)).Replace('-','') } finally { $sha.Dispose() }
if ($hash -ne '5E5A492A7FC098E293B0BCAFA39DBA0B6FA68B418245557844152124D1B80587') {
    throw "Does not match tested FlatOut 2 WARP configuration: $hash"
}
$dest = Join-Path $PSScriptRoot 'tested-warp'
New-Item -ItemType Directory -Path $dest -Force | Out-Null
$path = Join-Path $dest 'dgVoodoo.conf'
if (Test-Path -LiteralPath $path) {
    if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw 'Existing config differs; not overwriting' }
} else {
    [IO.File]::WriteAllBytes($path,$out)
}
Get-FileHash -LiteralPath $path
