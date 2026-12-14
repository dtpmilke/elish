"""Run the SYSTEM task body with local files and in-memory Windows state."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
RUN = "1" * 32
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$base = $env:R15_TEST_DIR
$run = $env:R15_TEST_RUN
$mode = $env:R15_TEST_MODE
$global:R15MockStart = if ($mode -eq 'recovery') {0} else {1}
$global:R15MockStopped = $false
function Get-ItemProperty($LiteralPath) {
    if ($LiteralPath -like '*Autologger*') {
        return @{Start=$global:R15MockStart;Guid=$run}
    }
    if ($LiteralPath -like '*CurrentControlSet*Control') {
        return @{SystemStartOptions=if ($mode -eq 'service') {'NODEBUG'} else {'DEBUG DEBUGPORT=NET'}}
    }
    throw "Unexpected registry path: $LiteralPath"
}
function Set-ItemProperty($LiteralPath,$Name,$Value) {
    if ($LiteralPath -notlike "*Autologger*ElishFrame15-$run" -or $Name -ne 'Start' -or $Value -ne 0) {
        throw 'Unexpected registry write'
    }
    $global:R15MockStart = 0
}
function Get-Item($LiteralPath) {
    if ($LiteralPath -notlike '*Autologger*') {throw 'Unexpected registry flush'}
    return [IO.MemoryStream]::new()
}
function Get-CimInstance { @{LastBootUpTime=[datetime]'2026-11-19T00:00:00Z'} }
function Get-EtwTraceSession($Name) {
    $file = if ($mode -eq 'badpath') {"$base\other.etl"} else {"$base\result\frame.etl.001"}
    return @{Name=$Name; LocalFilePath=$file}
}
function Stop-EtwTraceSession($Name) { $global:R15MockStopped=$true }
try { & "$base/startup.ps1" -Run $run } catch { if ($mode -ne 'badpath') {throw} }
@{start=$global:R15MockStart; stopped=$global:R15MockStopped} | ConvertTo-Json -Compress
"""


class BootTask(unittest.TestCase):
    def test_boot_receipt_is_debug_only_and_cannot_be_overwritten_on_recovery(self):
        for mode in ('debug', 'service', 'recovery', 'badpath'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                package = Path(temp) / ('r15-' + RUN)
                result = package / 'result'
                result.mkdir(parents=True)
                shutil.copy(HERE / 'startup.ps1', package)
                (result / 'exit.txt').touch()
                if mode == 'recovery':
                    (result / 'boot-started.json').write_text('previous-boot')
                env = dict(os.environ, R15_TEST_DIR=str(package), R15_TEST_RUN=RUN, R15_TEST_MODE=mode)
                proc = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy',
                                       'Bypass','-Command',SCRIPT], capture_output=True, text=True,
                                      env=env, timeout=20)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)['start'], 0)
                receipt = result / 'boot-started.json'
                if mode == 'debug':
                    boot = json.loads(receipt.read_bytes())
                    self.assertEqual((boot['run'],boot['mode']), (RUN,'debug'))
                    self.assertEqual(Path(boot['etl']), result / 'frame.etl.001')
                elif mode == 'recovery':
                    self.assertEqual(receipt.read_text(), 'previous-boot')
                else:
                    self.assertFalse(receipt.exists())
                    pattern = 'skipped-*' if mode == 'service' else 'startup-error-*'
                    self.assertEqual(len(list(result.glob(pattern))), 1)
