param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9-]+$')][string]$Name
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$capture = Join-Path $root 'work/tasks/nfsu-gpu-20261125/screenshot-tablet.ps1'
$remote = Join-Path $PSScriptRoot "nfsu-frame-$([guid]::NewGuid().ToString('N')).remote.ps1"
$output = Join-Path $PSScriptRoot "$Name.png"
if (Test-Path -LiteralPath $output) { throw "Will not overwrite $output" }
$source = (Get-Content -LiteralPath $capture -Raw).Replace('-Seconds 30','-Seconds 65').Replace('-lt 48','-lt 200')
$fullFrame = '$bmp.Save(''__PNG__.tmp'',[Drawing.Imaging.ImageFormat]::Png)'
$scaledFrame = @'
$preview=[Drawing.Bitmap]::new($bmp,[int]($b.Width/2),[int]($b.Height/2))
        try { $preview.Save('__PNG__.tmp',[Drawing.Imaging.ImageFormat]::Png) }
        finally { $preview.Dispose() }
'@
if (!$source.Contains($fullFrame)) { throw 'Screenshot template changed' }
$source = $source.Replace($fullFrame,$scaledFrame)
$source | Set-Content -LiteralPath $remote -Encoding UTF8
try {
    $result = @(powershell -NoProfile -File (Join-Path $root 'tools/remote-ps.ps1') -ScriptPath $remote -Address $Address)
    $line = $result | Where-Object {$_ -like 'PNG_BASE64=*'} | Select-Object -First 1
    if ($LASTEXITCODE -ne 0 -or !$line) { throw 'Tablet capture did not return a frame' }
    [IO.File]::WriteAllBytes($output,[Convert]::FromBase64String($line.Substring(11)))
    'CAPTURE_OK ' + $output
} finally {
    Remove-Item -LiteralPath $remote
}
