param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GamePid,
    [Parameter(Mandatory)][ValidateSet('Enter','Escape','Up','Down','Left','Right','TestProfile')][ValidateCount(1,6)][string[]]$Keys
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$template = Join-Path $PSScriptRoot 'nfsu-enter-vbs.remote.ps1'
$stage = Join-Path $PSScriptRoot "nfsu-menu-$([guid]::NewGuid().ToString('N')).remote.ps1"
$map = @{ Enter='{ENTER}'; Escape='{ESC}'; Up='{UP}'; Down='{DOWN}'; Left='{LEFT}'; Right='{RIGHT}'; TestProfile='650' }
$send = @($Keys | ForEach-Object { 'If Not sh.AppActivate({0}) Then WScript.Quit 4' -f $GamePid; 'sh.SendKeys "{0}"' -f $map[$_]; 'WScript.Sleep 800' }) -join "`r`n"
$source = (Get-Content -LiteralPath $template -Raw).Replace('2064',[string]$GamePid).Replace('sh.SendKeys "{ENTER}"',$send).Replace('NFSU_ENTER_DISPATCHED','NFSU_MENU_DISPATCHED')
$source | Set-Content -LiteralPath $stage -Encoding utf8
try {
    & powershell -NoProfile -File (Join-Path $root 'tools/remote-ps.ps1') -ScriptPath $stage -Address $Address
    if ($LASTEXITCODE -ne 0) { throw "Menu input failed ($LASTEXITCODE)" }
} finally {
    Remove-Item -LiteralPath $stage
}
