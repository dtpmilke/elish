$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
if ((Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name EnableSystemCache) -ne 1) {
    throw 'Expected EnableSystemCache=1'
}
if (Get-Process -Name Speed -ErrorAction SilentlyContinue) { throw 'NFSU is running' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
if ((Get-FileHash -LiteralPath (Join-Path $game 'Speed.exe')).Hash -ne 'C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7') {
    throw 'Unexpected game executable'
}

$action = '__ELISH_DG_ACTION__'
$configBytes = [Convert]::FromBase64String('__ELISH_DG_CONFIG__')
$configHash = '__ELISH_DG_HASH__'
$wrapperHash = '060CB161EB7A0C608A520185F0B334DB325AD71D69016BC26060C9D5B9651F7D'
$dll = Join-Path $game 'd3d9.dll'
$config = Join-Path $game 'dgVoodoo.conf'
switch ($action) {
    'Apply' {
        $source = 'C:\Games\dgVoodoo2\MS\x86\D3D9.dll'
        if ((Get-FileHash -LiteralPath $source).Hash -ne $wrapperHash) { throw 'Unexpected existing dgVoodoo2 binary' }
        if ((Test-Path -LiteralPath $dll) -or (Test-Path -LiteralPath $config)) { throw 'Existing game wrapper or configuration' }
        $token = [guid]::NewGuid().ToString('N')
        $tempConfig = "$config.$token.tmp"
        $tempDll = "$dll.$token.tmp"
        $placedConfig = $false
        try {
            [IO.File]::WriteAllBytes($tempConfig, $configBytes)
            [IO.File]::Copy($source, $tempDll)
            if ((Get-FileHash -LiteralPath $tempConfig).Hash -ne $configHash -or (Get-FileHash -LiteralPath $tempDll).Hash -ne $wrapperHash) {
                throw 'Staged wrapper failed verification'
            }
            [IO.File]::Move($tempConfig, $config)
            $placedConfig = $true
            [IO.File]::Move($tempDll, $dll)
        } catch {
            if ($placedConfig) { Remove-Item -LiteralPath $config }
            throw
        } finally {
            foreach ($path in $tempConfig,$tempDll) {
                if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
            }
        }
        "DGV_WRAPPER_APPLIED DLL=$wrapperHash CFG=$configHash"
    }
    'Restore' {
        if ((Get-FileHash -LiteralPath $dll).Hash -ne $wrapperHash -or (Get-FileHash -LiteralPath $config).Hash -ne $configHash) {
            throw 'Wrapper differs from test files'
        }
        Remove-Item -LiteralPath $dll,$config
        if ((Test-Path -LiteralPath $dll) -or (Test-Path -LiteralPath $config)) { throw 'Wrapper removal failed' }
        'DGV_WRAPPER_REMOVED'
    }
    'SwitchToHardware11' {
        $warpHash = '701A39AD150B6BAB4B0EFBA821C87DDDC582E95508E1ED4D7D8B359DF58D8B58'
        if ((Get-FileHash -LiteralPath $dll).Hash -ne $wrapperHash -or (Get-FileHash -LiteralPath $config).Hash -ne $warpHash) {
            throw 'Unexpected current WARP wrapper or configuration'
        }
        $warpBackup = 'C:\Games\elish-nfsu-wrapper-20261204\nfsu-warp.conf'
        if (Test-Path -LiteralPath $warpBackup) { throw 'Existing WARP backup' }
        $temp = "$config.$([guid]::NewGuid().ToString('N')).tmp"
        [IO.File]::WriteAllBytes($temp,$configBytes)
        try {
            if ((Get-FileHash -LiteralPath $temp).Hash -ne $configHash) { throw 'Staged D3D11 configuration changed' }
            [IO.File]::Replace($temp,$config,$warpBackup)
        } finally {
            if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
        }
        if ((Get-FileHash -LiteralPath $config).Hash -ne $configHash) { throw 'Unexpected live D3D11 configuration' }
        "DGV_HARDWARE11_ACTIVE DLL=$wrapperHash CFG=$configHash"
    }
    default { throw 'Missing wrapper action' }
}
