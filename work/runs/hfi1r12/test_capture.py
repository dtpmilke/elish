from pathlib import Path
import json
import os
import subprocess
import tempfile
import unittest

from analyze import dwm_identity
from history import DWM, DXGK, Record, retrieval_scope


class CaptureChecks(unittest.TestCase):
    def test_one_token_dwm_batch(self):
        def row(i, event, fields=None):
            return Record(i, DXGK if event == 173 else DWM, event, 11, 22, fields or {})
        retired = row(2, 173)
        batch = [row(1, 63), retired, row(3,64,{'hr':'0','cTokenCount':'1'}),
                 row(4,65,{'cTotalTokenCount':'1'})]
        self.assertEqual(retrieval_scope(batch, retired)['fetch'], 3)
        self.assertIsNone(retrieval_scope(batch + [row(2,173)], retired))
        self.assertIsNone(retrieval_scope(batch[:-1], retired))

    def test_pid_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder/'started.json').write_text('{"desktop_session":1}')
            def snapshot(label, start):
                row = dict(session=1, pid=45, image='dwm', start_utc=start)
                (folder/f'dwm-{label}.json').write_text(json.dumps([row]))
            snapshot('before', 'A')
            snapshot('after', 'A')
            self.assertEqual(dwm_identity(folder,45)['status'], 'same_dwm_lifetime_brackets_probe')
            snapshot('after', 'B')
            self.assertNotEqual(dwm_identity(folder,45)['status'], 'same_dwm_lifetime_brackets_probe')

    def test_windows_capture_path_with_simulated_provider_and_probe(self):
        # Use the production script with a new directory, but intercept every recorder,
        # process launch and wait. Verify that the probe can run only after session start.
        script = r"""
param($Capture,$Out)
$ErrorActionPreference='Stop'
$env:PSModulePath="$PSHOME\Modules"
$global:r12TestEvents=@()
function logman.exe {
    $global:r12TestEvents+=$args[0]
    $global:LASTEXITCODE=0
}
function Get-Process { param($Name,$ErrorAction); return }
function Start-Sleep { param($Seconds) }
function Start-Process {
    param($FilePath,[switch]$PassThru,$WorkingDirectory,[switch]$NoNewWindow,
          $RedirectStandardOutput,$RedirectStandardError)
    if($global:r12TestEvents -ne 'create' -or !(Test-Path "$Out/dwm-before.json")) { throw 'Probe started too early' }
    $global:r12TestEvents+='probe'
    [pscustomobject]@{Id=5696}
}
& $Capture -Directory $Out
if (($global:r12TestEvents -join ',') -ne 'create,probe,stop') {throw 'Unexpected lifecycle'}
"""
        shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            stub = folder/'simulate.ps1'
            stub.write_text(script, encoding='ascii')
            capture = Path(__file__).with_name('capture.ps1').resolve()
            out = folder/'result'
            subprocess.run([str(shell),'-NoProfile','-ExecutionPolicy','Bypass','-File',
                            str(stub),str(capture),str(out)],check=True)
            self.assertEqual((out/'oneframe.pid').read_text().strip(),'5696')
            self.assertTrue((out/'stopped.txt').exists())
            self.assertEqual(len((out/'providers.txt').read_text().splitlines()),5)


if __name__ == '__main__':
    unittest.main()
