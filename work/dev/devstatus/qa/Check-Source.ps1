# QA check 1+2: PS 5.1 parse + byte-level encoding/content (ASCII, BOM).
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'SOURCE-SYNTAX-ENCODING'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
Add-Evidence $r ("target: " + $scriptPath)

if (-not (Test-Path -LiteralPath $scriptPath)) {
    Add-Finding $r 'F1' 'devstatus.ps1' 'file missing' ('Test-Path=False: ' + $scriptPath) 'create the file'
    Format-Result $r | Out-Null
    Write-JsonFile -Path (Join-Path $OutDir 'check-source.json') -Object $r
    exit 1
}

# ---- 1. PS 5.1 parse (this host runs Windows PowerShell 5.1) ----
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($scriptPath, [ref]$tokens, [ref]$parseErrors)
Add-Evidence $r ("host PSVersion=" + $PSVersionTable.PSVersion.ToString())
Add-Evidence $r ("tokens=" + $tokens.Count + " astExtentLines=" + $ast.Extent.EndLineNumber)
if ($parseErrors -and $parseErrors.Count -gt 0) {
    foreach ($e in $parseErrors) {
        Add-Finding $r 'F1' ("devstatus.ps1:" + $e.Extent.StartLineNumber + ":" + $e.Extent.StartColumnNumber) `
            ('parse error: ' + $e.Message) ($e.Extent.Text) 'fix syntax for PS 5.1'
    }
} else {
    Add-Evidence $r 'parse: 0 errors (PS 5.1 parser)'
}
$funcNames = @()
$fnAsts = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)
foreach ($f in $fnAsts) { $funcNames += $f.Name }
Add-Evidence $r ('functions=' + ($funcNames -join ','))

# PS7-only operator sanity (belt and braces; 5.1 parser already rejects these)
$text = $null
$bytes = Get-FileBytes -Path $scriptPath
$text = Get-BytesText -Bytes $bytes
foreach ($pat in @(@('ternary ?:', '\?\s*[^:\r\n]+\s*:\s*[^=\s]'), @('null-coalescing ??', '\?\?'), @('null-conditional ?.', '\?\.'))) {
    if ($text -match $pat[1]) { Add-Finding $r 'F2' 'devstatus.ps1' ('PS7-only construct detected: ' + $pat[0]) $Matches[0] 'rewrite for PS 5.1' }
}

# ---- 2. Encoding ----
Add-Evidence $r ('fileSize=' + $bytes.Length + ' firstBytes=' + (($bytes[0..([Math]::Min(5, $bytes.Length - 1))] | ForEach-Object { $_.ToString('X2') }) -join ' '))
$bomOk = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
if (-not $bomOk) {
    Add-Finding $r 'F3' 'devstatus.ps1:1' 'first 3 bytes are not EF BB BF (UTF-8 BOM)' ('got: ' + (($bytes[0..2] | ForEach-Object { $_.ToString('X2') }) -join ' ')) 'write file as UTF-8 with BOM'
} else {
    Add-Evidence $r 'BOM: EF BB BF present'
}
$nonAscii = Find-FirstNonAscii -Bytes $bytes -StartIndex 3
if ($nonAscii -ge 0) {
    $ctx = $bytes[([Math]::Max(3, $nonAscii - 20))..([Math]::Min($bytes.Length - 1, $nonAscii + 20))]
    Add-Finding $r 'F4' ('devstatus.ps1 byte offset ' + $nonAscii) 'non-ASCII byte after BOM (must be pure ASCII; no Cyrillic)' ('byte=0x' + $bytes[$nonAscii].ToString('X2') + ' context=' + (($ctx | ForEach-Object { $_.ToString('X2') }) -join ' ')) 'replace non-ASCII characters with ASCII'
} else {
    Add-Evidence $r ('all bytes after BOM < 0x80 (pure ASCII, ' + ($bytes.Length - 3) + ' payload bytes)')
}
# Explicit Cyrillic byte check (UTF-8 Cyrillic is 0xD0/0xD1 lead bytes)
$cyr = 0
for ($i = 3; $i -lt $bytes.Length; $i++) { if ($bytes[$i] -ge 0xD0 -and $bytes[$i] -le 0xD3) { $cyr++ } }
if ($cyr -gt 0) { Add-Finding $r 'F5' 'devstatus.ps1' 'possible UTF-8 Cyrillic bytes detected' ('count=' + $cyr) 'use ASCII transliteration' }
Add-Evidence $r ('lineCount=' + (($text -split "`n").Count))
$r.Metrics['fileSize'] = $bytes.Length
$r.Metrics['functions'] = $funcNames.Count
$r.Metrics['parseErrors'] = if ($parseErrors) { $parseErrors.Count } else { 0 }

Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-source.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
