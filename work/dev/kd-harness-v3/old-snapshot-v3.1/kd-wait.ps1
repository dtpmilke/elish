# kd-wait.ps1 v3: wait for a log pattern ONLY in text written after a remembered offset (never old lines).
#   kd-wait.ps1 -Mark                                  prints a position token (gen:offset)
#   kd-wait.ps1 -Pattern 'Breakpoint \d+ hit' -Since <token> -TimeoutSeconds 60
#   kd-wait.ps1 -Pattern '...'                         -Since omitted = from NOW (not from the file start)
# Exit: 0 found, 14 not found. ASCII-only file.
[CmdletBinding(PositionalBinding = $false)]
param([string]$KdDir = '', [string]$Pattern = '', [string]$Since = '', [int]$TimeoutSeconds = 30, [switch]$Mark)
. (Join-Path $PSScriptRoot 'kdv3-lib.ps1')
$root = Resolve-KdRoot $KdDir
if ($Mark) { Get-KdLogPos $root; exit 0 }
if (-not $Pattern) { [Console]::Error.WriteLine('kd-wait: -Pattern or -Mark required'); exit 1 }
$w = Wait-KdLog -Root $root -Pattern $Pattern -Token $Since -TimeoutSeconds $TimeoutSeconds
ConvertTo-Json -InputObject ([ordered]@{ Found = $w.Found; Match = $w.Match; StartToken = $w.StartToken; EndToken = $w.Token }) -Depth 3
if ($w.Found) { exit 0 } else { exit 14 }
