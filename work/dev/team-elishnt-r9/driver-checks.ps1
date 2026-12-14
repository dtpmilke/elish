param(
  [Parameter(Mandatory = $true)][string]$Src,       # исходник .c
  [Parameter(Mandatory = $true)][string]$Rules      # файл правил ACCEPTANCE.txt
)
# driver-checks.ps1 - механическая приёмка исходника драйвера (без участия модели).
# Формат правил, по одной на строку (пустые и # - пропускаются):
#   forbid:<regex>                 - шаблон не должен встречаться во всём файле (вне комментариев)
#   must:<regex>                   - шаблон должен встречаться хотя бы раз
#   noblock:<ИмяФункции>           - в теле функции нет KeDelayExecutionThread/KeWaitFor*/KeStallExecutionProcessor
#   nocall:<ИмяФункции>:<regex>    - в теле функции нет шаблона
#   mustcall:<ИмяФункции>:<regex>  - в теле функции есть шаблон
# Код выхода: 0 - все правила выполнены, 1 - есть нарушения, 2 - ошибка входных данных.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
if (-not (Test-Path $Src)) { "ERROR: нет исходника $Src"; exit 2 }
if (-not (Test-Path $Rules)) { "ERROR: нет файла правил $Rules"; exit 2 }
$raw = [IO.File]::ReadAllText($Src)
# Убираем комментарии и строковые литералы, сохраняя переводы строк (номера строк остаются верными).
$sb = New-Object Text.StringBuilder     # без комментариев и без содержимого строк (для разбора тел функций)
$sbS = New-Object Text.StringBuilder    # без комментариев, строки сохранены (для forbid/must по тексту, например ver=r8)
$i = 0; $n = $raw.Length
while ($i -lt $n) {
  $c = $raw[$i]; $d = if ($i + 1 -lt $n) { $raw[$i + 1] } else { [char]0 }
  if ($c -eq '/' -and $d -eq '*') { $i += 2; while ($i + 1 -lt $n -and -not ($raw[$i] -eq '*' -and $raw[$i + 1] -eq '/')) { if ($raw[$i] -eq "`n") { [void]$sb.Append("`n"); [void]$sbS.Append("`n") }; $i++ }; $i += 2; [void]$sb.Append(' '); [void]$sbS.Append(' '); continue }
  if ($c -eq '/' -and $d -eq '/') { while ($i -lt $n -and $raw[$i] -ne "`n") { $i++ }; continue }
  if ($c -eq '"') {
    [void]$sb.Append('""'); [void]$sbS.Append('"'); $i++
    while ($i -lt $n -and $raw[$i] -ne '"') { if ($raw[$i] -eq '\') { [void]$sbS.Append($raw[$i]); $i++ }; if ($i -lt $n) { [void]$sbS.Append($raw[$i]) }; $i++ }
    [void]$sbS.Append('"'); $i++; continue
  }
  [void]$sb.Append($c); [void]$sbS.Append($c); $i++
}
$code = $sb.ToString()
$codeS = $sbS.ToString()

function FuncBody([string]$name) {
  $m = [regex]::Matches($code, "(?m)^[A-Za-z_][\w\s\*]*\b$([regex]::Escape($name))\s*\(")
  foreach ($x in $m) {
    $open = $code.IndexOf('{', $x.Index)
    $semi = $code.IndexOf(';', $x.Index)
    if ($open -lt 0 -or ($semi -ge 0 -and $semi -lt $open)) { continue }   # прототип
    $depth = 0
    for ($p = $open; $p -lt $code.Length; $p++) {
      if ($code[$p] -eq '{') { $depth++ } elseif ($code[$p] -eq '}') { $depth--; if ($depth -eq 0) { return $code.Substring($open, $p - $open + 1) } }
    }
  }
  return $null
}
function LineOf([string]$text, [int]$idx) { ($text.Substring(0, $idx) -split "`n").Count }

$fail = 0; $pass = 0
foreach ($line in Get-Content -Encoding UTF8 $Rules) {
  $l = $line.Trim(); if ($l -eq '' -or $l.StartsWith('#')) { continue }
  $parts = $l -split ':', 3; $kind = $parts[0].ToLower()
  switch ($kind) {
    'forbid' {
      $re = $l.Substring(7); $m = [regex]::Match($codeS, $re)
      if ($m.Success) { "FAIL forbid '$re' - строка $(LineOf $codeS $m.Index)"; $fail++ } else { "PASS forbid '$re'"; $pass++ } }
    'must' {
      $re = $l.Substring(5)
      if ([regex]::IsMatch($codeS, $re)) { "PASS must '$re'"; $pass++ } else { "FAIL must '$re' - не найдено"; $fail++ } }
    'noblock' {
      $fn = $parts[1].Trim(); $b = FuncBody $fn
      if ($null -eq $b) { "FAIL noblock ${fn}: функция не найдена"; $fail++ }
      else { $m = [regex]::Match($b, 'KeDelayExecutionThread|KeWaitFor\w+|KeStallExecutionProcessor')
        if ($m.Success) { "FAIL noblock ${fn}: найдено '$($m.Value)'"; $fail++ } else { "PASS noblock $fn"; $pass++ } } }
    'nocall' {
      $fn = $parts[1].Trim(); $re = $parts[2]; $b = FuncBody $fn
      if ($null -eq $b) { "FAIL nocall ${fn}: функция не найдена"; $fail++ }
      elseif ([regex]::IsMatch($b, $re)) { "FAIL nocall ${fn}: найдено '$re'"; $fail++ } else { "PASS nocall $fn '$re'"; $pass++ } }
    'mustcall' {
      $fn = $parts[1].Trim(); $re = $parts[2]; $b = FuncBody $fn
      if ($null -eq $b) { "FAIL mustcall ${fn}: функция не найдена"; $fail++ }
      elseif ([regex]::IsMatch($b, $re)) { "PASS mustcall $fn '$re'"; $pass++ } else { "FAIL mustcall ${fn}: не найдено '$re'"; $fail++ } }
    default { "ERROR: неизвестное правило '$l'"; exit 2 }
  }
}
"ИТОГ: PASS=$pass FAIL=$fail"
if ($fail -gt 0) { exit 1 } else { exit 0 }
