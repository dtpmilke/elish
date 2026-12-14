$ErrorActionPreference = 'Stop'
$target = 'C:\Games\elish-qdi-observe-20261205'
if ($target -ne 'C:\Games\elish-qdi-observe-20261205') { throw 'Unexpected target' }
'TARGET=' + $target
if (Test-Path -LiteralPath $target) { Get-ChildItem -LiteralPath $target -Force | Select-Object Name,Length,LastWriteTime } else { 'ABSENT' }
$key = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine','Registry64').OpenSubKey('SOFTWARE\QCOM\Drivers\DxKMD\Miniport',$false)
if ($key) { 'MINIPORT_KEY_PRESENT=True'; $key.GetValueNames() | ForEach-Object { $_ + '=' + $key.GetValue($_) } ; $key.Dispose() } else { 'MINIPORT_KEY_PRESENT=False' }
if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
'CLEANED=' + (-not (Test-Path -LiteralPath $target))
