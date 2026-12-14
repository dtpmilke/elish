# validate-preset.ps1 -Preset <file.kd> - offline syntax check of a kd preset with the kd-v3 wrapper validator
# (Test-KdCommandLine from tools\kd-v3\kdv3-lib.ps1). Read-only; prints one line per command, non-OK lines are marked.
param([Parameter(Mandatory = $true)][string]$Preset)
. 'C:\elish-pc\tools\kd-v3\kdv3-lib.ps1'
$n = 0; $bad = 0; $cnt = 0
foreach ($raw in (Get-Content -LiteralPath $Preset -Encoding UTF8)) {
  $n++; $l = $raw.Trim()
  if (-not $l -or $l.StartsWith('#')) { continue }
  $cnt++
  $c = Test-KdCommandLine -Line $l -Normalize
  $short = if ($l.Length -gt 70) { $l.Substring(0, 70) } else { $l }
  $flag = if ($c.Ok -and -not $c.Changed -and -not $c.Errors -and -not $c.Warnings) { 'ok ' } else { $bad++; 'BAD' }
  "{0} {1,3} changed={2} err=[{3}] warn=[{4}] :: {5}" -f $flag, $n, $c.Changed, ($c.Errors -join '; '), ($c.Warnings -join '; '), $short
  if ($c.Changed) { "    -> " + $c.Command }
}
"TOTAL commands=$cnt not_ok=$bad"
