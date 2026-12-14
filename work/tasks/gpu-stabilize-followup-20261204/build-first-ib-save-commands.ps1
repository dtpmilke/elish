param(
    [Parameter(Mandatory)][string]$BindingPath,
    [Parameter(Mandatory)][ValidatePattern('^dwm-save-[a-z0-9-]{1,22}$')][string]$RunTag
)
$ErrorActionPreference = 'Stop'
$binding = Get-Content -LiteralPath $BindingPath -Raw | ConvertFrom-Json
$module = 'qcdxkm8250'
$run = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "kd-$RunTag")).Path.Replace('\','/')
if ($run -notmatch '^[A-Za-z]:/[A-Za-z0-9_/.-]+$') { throw 'Invalid diagnostic output path' }
$cpTemplate = Join-Path $PSScriptRoot 'observe-cp.kd'
if ((Get-FileHash -LiteralPath $cpTemplate).Hash -ne '2722CE8A2E65D5C179FDB236155434FFD8348338FDFA845C7C8D5BD91882C071') {
    throw 'The verified CP observer changed'
}

function Read-Hex([string]$Text, [string]$Pattern) {
    if ($Text -notmatch $Pattern) { throw 'Malformed address or fence in the episode binding' }
    return [Convert]::ToUInt64($Text.Substring(2),16)
}

function Guard([string[]]$Checks, [string]$Good, [string]$Miss = '') {
    for ($i = $Checks.Count - 1; $i -ge 0; $i--) {
        $Good = '.if (' + $Checks[$i] + ') { ' + $Good + ' }'
        if ($Miss) { $Good += ' .else { ' + $Miss + ' }' }
    }
    return $Good
}

$h = Read-Hex $binding.device_cpu_va '^0xffff[0-9a-f]{12}$'
$c = Read-Hex $binding.context_cpu_va '^0xffff[0-9a-f]{12}$'
$g = Read-Hex $binding.gpu_save_record '^0x[0-9a-f]{1,13}$'
$fence = Read-Hex $binding.preempt_fence '^0x[0-9a-f]{1,8}$'
if (($h -band 7) -or ($c -band 7) -or ($g -band 7) -or !$g -or $g -ge 0x2000000000000) { throw 'Binding addresses are out of bounds' }
$done = [uint32]$binding.completed
$started = [uint32]$binding.started
$submitted = [uint32]$binding.submitted
if ((([long]$started - $done) -band 0xffffffffL) -ne 1 -or (([long]$submitted - $done) -band 0xffffffffL) -ne 2) {
    throw 'Binding must identify the first of two pending packets'
}

$device = '0x{0:x}' -f $h
$ctx = '0x{0:x}' -f $c
$gpu = '0x{0:x}' -f $g
$preemptFence = '0x{0:x}' -f $fence
$p = "poi($device+0x12c8)"
$f = "poi($device+0x298)"
$cpu = "poi($ctx+0x90)"
$rawGpu = "poi($ctx+0xc0)"
$sameEpisode = @(
    ('$vvalid(' + $device + ',0x12d0)!=0'),
    "dwo($device+0x78)==0xdeadbeef", "(dwo($device+0x7c)&1)!=0", "(dwo($device+0x1080)&0x04000000)!=0",
    ('$vvalid(' + $p + ',0x10)!=0'), ('$vvalid(' + $f + ',0x58)!=0'),
    "dwo($p)==0x4000", ('dwo({0}+0xc)==0x{1:x}' -f $p, $submitted), ('dwo({0})==0x{1:x}' -f $f, $started),
    ('dwo({0}+8)==0x{1:x}' -f $f, $done),
    ('$vvalid(' + $ctx + ',0xc8)!=0'), "dwo($ctx)==0xbaddf00d", "poi($ctx+8)==$device",
    "dwo($ctx+0x88)==0x210000", "dwo($ctx+0x98)==1", "poi($ctx+0xa0)==$ctx+0xb0",
    "($rawGpu&0x1ffffffffffff)==$gpu", "($cpu&7)==0", "($cpu&0xffff000000000000)==0xffff000000000000",
    ('$vvalid(' + $cpu + ',0xb88)!=0')
)

$beforePath = "$run/ib1-save-before.bin"
$afterPath = "$run/ib1-save-after.bin"
$afterScriptPath = "$run/save-after-body.kd"
$before = 'r @$t10=0; r @$t11=0; ' + (Guard (
    @("@pc==$module+0x1cd34", "(@x1&0xffffffff)==$preemptFence", "@x0==$device", "@x20==$device") +
    $sameEpisode + @("dwo($f+0x54)!=$preemptFence")
) (".echo [ELISH-IB1-SAVE-BEFORE]; dq $ctx+0x90 L1; dq $ctx+0xc0 L1; .writemem $beforePath $cpu Lb88; " +
    'r @$t10=' + $cpu + '; r @$t11=' + $rawGpu + '; .echo [ELISH-IB1-SAVE-BEFORE-END]') '.echo [ELISH-IB1-SAVE-BEFORE-SKIPPED]')

$cpDevice = 'poi(poi(poi(@sp+0xf0)+0x60)+0x638)'
$after = Guard (@("@pc==$module+0x190a4", "$cpDevice==$device", '@$t10!=0') + $sameEpisode +
    @("dwo($f+0x54)==$preemptFence", "$cpu==@`$t10", "$rawGpu==@`$t11")) (
    ".echo [ELISH-IB1-SAVE-AFTER]; dq $ctx+0x90 L1; dq $ctx+0xc0 L1; .writemem $afterPath $cpu Lb88; .echo [ELISH-IB1-SAVE-AFTER-END]"
) '.echo [ELISH-IB1-SAVE-AFTER-SKIPPED]'

$template = (Get-Content -LiteralPath $cpTemplate -Raw).Trim()
$anchor = '.echo [ELISH-P2J-FENCE-END];'
if ($template.IndexOf($anchor) -lt 0 -or $template.IndexOf($anchor) -ne $template.LastIndexOf($anchor)) {
    throw 'Expected one guarded CP fence marker'
}
$cp = $template.Replace($anchor, ($anchor + ' $$>a<' + $afterScriptPath + ';'))
$files = @{
    'save-before.kd' = $before
    'save-after-body.kd' = $after
    'observe-cp-save.kd' = $cp
}
foreach ($path in @($beforePath, $afterPath) + @($files.Keys | ForEach-Object {"$run/$_"})) {
    if (Test-Path -LiteralPath $path) { throw "Output already exists at $path" }
}
foreach ($name in $files.Keys) {
    $line = $files[$name]
    if ($line.Length -gt 3750 -or $line -match '[\r\n]') { throw "KD command exceeds the envelope for $name" }
}
foreach ($name in $files.Keys) {
    [IO.File]::WriteAllText("$run/$name", $files[$name] + [Environment]::NewLine, [Text.Encoding]::ASCII)
}
"SAVE_COMMANDS_PREPARED=$run"
