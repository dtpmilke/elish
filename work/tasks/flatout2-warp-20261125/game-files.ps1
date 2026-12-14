param([string]$Mode)
$ErrorActionPreference = 'Stop'
$game = 'C:\Games\FlatOut 2'
$stage = 'C:\Games\FO2-warp-20261125'
$original = Join-Path $stage 'original'
$seed = Join-Path $stage 'seed'
$pattern = '\.(dll|ini|cfg|conf|log)$'
if (-not (Test-Path -LiteralPath "$game\FlatOut2.exe" -PathType Leaf)) { throw 'Game executable missing' }

function RootFiles($base) {
    Get-ChildItem -Force -File -LiteralPath $base | Where-Object Name -Match $pattern
}
function Manifest($base) {
    $files = @(RootFiles $base)
    $save = Join-Path $base 'Savegame'
    if (Test-Path -LiteralPath $save) {
        $files += @(Get-ChildItem -Force -File -Recurse -LiteralPath $save)
        'SAVEGAME_DIR=PRESENT'
    } else { 'SAVEGAME_DIR=ABSENT' }
    foreach ($file in $files | Sort-Object FullName) {
        '{0} {1}' -f (Get-FileHash -LiteralPath $file.FullName).Hash,$file.FullName.Substring($base.Length + 1)
    }
}
function SaveCopy($destination) {
    if (Test-Path -LiteralPath $destination) { throw "Backup already exists: $destination" }
    New-Item -ItemType Directory -Path $destination | Out-Null
    foreach ($f in RootFiles $game) { Copy-Item -LiteralPath $f.FullName -Destination $destination }
    if (Test-Path -LiteralPath "$game\Savegame") {
        Copy-Item -LiteralPath "$game\Savegame" -Destination $destination -Recurse
    }
    Verify $destination $game
}
function Verify($expected,$actual) {
    $a = @(Manifest $expected)
    $b = @(Manifest $actual)
    if (Compare-Object $a $b) { throw "Manifest mismatch: $expected vs $actual" }
    $b
}
function ReplaceFrom($source) {
    if (-not (Test-Path -LiteralPath $source -PathType Container)) { throw "No backup: $source" }
    foreach ($f in RootFiles $game) {
        if (-not (Test-Path -LiteralPath (Join-Path $source $f.Name))) {
            Remove-Item -LiteralPath $f.FullName -Force
        }
    }
    foreach ($f in RootFiles $source) { Copy-Item -LiteralPath $f.FullName -Destination $game -Force }
    if (Test-Path -LiteralPath "$game\Savegame") {
        $hold = Join-Path $stage ('save-from-run-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
        Move-Item -LiteralPath "$game\Savegame" -Destination $hold
    }
    if (Test-Path -LiteralPath "$source\Savegame") {
        Copy-Item -LiteralPath "$source\Savegame" -Destination $game -Recurse
    }
    Verify $source $game
}
function ChangeConfig($file,$key,$expected,$new) {
    $bytes = [IO.File]::ReadAllBytes($file)
    $encoding = [Text.Encoding]::GetEncoding(28591)
    $text = $encoding.GetString($bytes)
    $regex = [regex]('(?im)^([ \t]*' + [regex]::Escape($key) + '[ \t]*=[ \t]*)([a-z0-9_]+)')
    $matchesApi = $regex.Matches($text)
    if ($matchesApi.Count -ne 1 -or $matchesApi[0].Groups[2].Value -ne $expected) {
        throw "Unexpected $key in $file"
    }
    [IO.File]::WriteAllBytes($file,$encoding.GetBytes($regex.Replace($text,('${1}' + $new),1)))
}
function OutputApi($file,$expected,$new) { ChangeConfig $file 'OutputAPI' $expected $new }
if ($Mode -notin 'inspect','seed' -and (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue)) {
    throw 'Close FlatOut2 before changing files'
}
$dgRoot = 'C:\Games\dgVoodoo2'
$dgDll = @(Get-ChildItem -LiteralPath $dgRoot -Filter D3D9.dll -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object FullName -Match '\\MS\\x86\\D3D9\.dll$')
$dgCfg = Join-Path $stage 'dgVoodoo.conf'
switch ($Mode) {
    inspect {
        Get-FileHash -LiteralPath "$game\FlatOut2.exe"
        Manifest $game
        $dgDll.FullName
        "CONFIG_TEMPLATE=$dgCfg PRESENT=$(Test-Path -LiteralPath $dgCfg -PathType Leaf)"
        "D3DX9_30_X86=$(Test-Path -LiteralPath C:\Windows\SysWOW64\d3dx9_30.dll)"
        "D3DX9_43_X86=$(Test-Path -LiteralPath C:\Windows\SysWOW64\d3dx9_43.dll)"
        "OPENAL_X86=$(Test-Path -LiteralPath C:\Windows\SysWOW64\OpenAL32.dll)"
        quser.exe
    }
    snapshot { SaveCopy $original }
    seed { SaveCopy $seed }
    base { ReplaceFrom $seed }
    resetdevice {
        if (-not (Test-Path -LiteralPath $original)) { throw 'Backup missing' }
        Move-Item -LiteralPath "$game\Savegame\device.cfg" -Destination (Join-Path $stage ('device-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.cfg'))
    }
    warp {
        if ($dgDll.Count -ne 1 -or -not (Test-Path -LiteralPath $dgCfg -PathType Leaf)) {
            throw 'Expected one packaged MS\x86\D3D9.dll and config template'
        }
        ReplaceFrom $seed
        Copy-Item -LiteralPath $dgDll[0].FullName -Destination "$game\d3d9.dll" -Force
        Copy-Item -LiteralPath $dgCfg -Destination "$game\dgVoodoo.conf" -Force
        OutputApi "$game\dgVoodoo.conf" 'bestavailable' 'd3d11warp'
        Manifest $game
    }
    fl11 {
        $warpDll = (Get-FileHash -LiteralPath "$game\d3d9.dll").Hash
        if ($dgDll.Count -ne 1 -or (Get-FileHash -LiteralPath $dgDll[0].FullName).Hash -ne $warpDll) { throw 'Unexpected active DLL' }
        OutputApi "$game\dgVoodoo.conf" 'd3d11warp' 'd3d11_fl11_0'
        Manifest $game
    }
    fl11window {
        $expectedDll = '060CB161EB7A0C608A520185F0B334DB325AD71D69016BC26060C9D5B9651F7D'
        $expectedConfig = '0475551FD3DEA34ACE41BF445E116241FBA471EE27B0F703AB13BF4B97A1F617'
        $expectedDevice = 'F1087E622D561B2FB0468884E21CE22D697D5520667A341334AF0AF5A5AAC388'
        if ($dgDll.Count -ne 1 -or (Get-FileHash -LiteralPath $dgDll[0].FullName).Hash -ne $expectedDll) {
            throw 'Hardware comparison requires the same dgVoodoo DLL'
        }
        $originalDevice = Get-ChildItem -LiteralPath $stage -Directory -Filter 'save-from-run-*' |
            ForEach-Object { Join-Path $_.FullName 'device.cfg' } |
            Where-Object { (Test-Path -LiteralPath $_ -PathType Leaf) -and (Get-FileHash -LiteralPath $_).Hash -eq $expectedDevice } |
            Select-Object -First 1
        if (-not $originalDevice) { throw 'Cannot recover the exact FL11 device.cfg' }
        $trialConfig = Join-Path $stage 'fl11-window-dgVoodoo.conf'
        Copy-Item -LiteralPath $dgCfg -Destination $trialConfig
        OutputApi $trialConfig 'bestavailable' 'd3d11_fl11_0'
        if ((Get-FileHash -LiteralPath $trialConfig).Hash -ne $expectedConfig) { throw 'Prior FL11 config hash mismatch' }
        ChangeConfig $trialConfig 'FullScreenMode' 'true' 'false'
        ReplaceFrom $seed
        Copy-Item -LiteralPath $originalDevice -Destination "$game\Savegame\device.cfg" -Force
        Copy-Item -LiteralPath $dgDll[0].FullName -Destination "$game\d3d9.dll" -Force
        Copy-Item -LiteralPath $trialConfig -Destination "$game\dgVoodoo.conf" -Force
        'DIFF_FROM_FL11=FullScreenMode:true->false'
        Manifest $game
    }
    d3d12 {
        $backup = Join-Path $stage 'd3d12-pretrial'
        $conf = Join-Path $stage 'd3d12-game.conf'
        $moved = Join-Path $stage 'd3d12-save-moved'
        if ((Test-Path $moved) -or (Get-ScheduledTask -TaskName 'elish-fo2-warp-20261125' -ErrorAction SilentlyContinue)) {
            throw 'Trial state already exists'
        }
        if ($dgDll.Count -ne 1 -or (Get-FileHash -LiteralPath $dgDll[0].FullName).Hash -ne '060CB161EB7A0C608A520185F0B334DB325AD71D69016BC26060C9D5B9651F7D') {
            throw 'Wrong wrapper'
        }
        if ((Get-FileHash -LiteralPath $conf).Hash -ne 'D14C11E6AB2C13DCE3BD423FC2DBCD754F2C11C92F282BED188973DB446BB5FC') { throw 'Wrong game config' }
        if ((Test-Path "$game\d3d9.dll") -or (Test-Path "$game\dgVoodoo.conf")) { throw 'Game already has a wrapper; do not overwrite it' }
        if (!(Test-Path "$seed\Savegame\device.cfg")) { throw 'Race seed missing' }
        SaveCopy $backup | ForEach-Object { "BEFORE $_" }
        try {
            if (Test-Path "$game\Savegame") { Move-Item -LiteralPath "$game\Savegame" -Destination $moved }
            Copy-Item -LiteralPath "$seed\Savegame" -Destination $game -Recurse
            Copy-Item -LiteralPath $dgDll[0].FullName -Destination "$game\d3d9.dll"
            Copy-Item -LiteralPath $conf -Destination "$game\dgVoodoo.conf"
            Manifest $game | ForEach-Object { "TRIAL $_" }
        } catch {
            ReplaceFrom $backup
            throw
        }
    }
    restored3d12 {
        ReplaceFrom (Join-Path $stage 'd3d12-pretrial')
        'PRETRIAL_MANIFEST_MATCH'
    }
    restore { ReplaceFrom $original }
    cleanup { Unregister-ScheduledTask -TaskName 'elish-fo2-warp-20261125' -Confirm:$false }
    default { throw "Unknown mode $Mode" }
}
