"""Derive local, reviewable remote runners. Does not access the device."""
from pathlib import Path
import json

here = Path(__file__).resolve().parent
signed = json.loads((here/'FWT4-SIGNED.json').read_text())
for variant, item in signed.items():
    directory = here/('fwt4-'+variant)
    apply = r'''$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne '__SWITCH__') { throw 'Switch script changed' }
if ((Get-FileHash (Join-Path $dir 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '__PREP__') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Apply -Source (Join-Path $dir 'qcdxkm8250.signed.sys')
if ($LASTEXITCODE -ne 0) { throw 'Apply refused' }
'APPLY_VERIFIED'
'''.replace('__SWITCH__', item['switch_sha256']).replace('__PREP__', item['prep_sha256'])
    rollback = r'''$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne '__SWITCH__') { throw 'Switch script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Rollback -Source (Join-Path $dir 'p1x.sys')
if ($LASTEXITCODE -ne 0) { throw 'Rollback refused' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'ROLLBACK_SHUTDOWN_SCHEDULED'
'''.replace('__SWITCH__', item['switch_sha256'])
    end = r'''$ErrorActionPreference='Stop'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'END_SHUTDOWN_SCHEDULED'
'''
    for name, text in [('apply.ps1', apply), ('rollback.ps1', rollback), ('end.ps1', end)]:
        (directory/name).write_text(text, encoding='utf-8-sig')
