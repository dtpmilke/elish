"""Run the offline gate against archived DxgKrnl and a still-open private trace."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SHELL = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
RUN = "0123456789abcdef0123456789abcdef"
BOOT = "2001-01-01T00:00:01.0000000Z"
ARCHIVES = (
    ("hfi1r11", "ElishFrame-390406362ba5401f8596fe4f1c13fe1c", 514),
    ("hfi1r12", "ElishFrame12-2fb0357b2ced4c638cec0d0442b1fc62", 329),
)


class DiskProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.bins = Path(tmp.name)
        cls.env = dict(os.environ, PSModulePath=str(SHELL.parent / "Modules"))
        for mode in ("Production", "TestWriter", "TestReader"):
            subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            HERE/"build-proof.ps1", "-Arch", "x64", "-Mode", mode,
                            "-OutFile", cls.bins/f"{mode}.exe"], check=True,
                           capture_output=True, env=cls.env)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.result = Path(tmp.name)
        self.etl = self.result/"frame.etl.0001"

    def call(self, code, **params):
        script = "$ErrorActionPreference='Stop'; . $env:GATE; " + code
        env = dict(self.env, GATE=str(HERE/"gate.ps1"), DIR=str(self.result),
                   RUN=RUN, BOOT=BOOT, READER=str(self.bins/"Production.exe"))
        env.update(params)
        return subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                              env=env, check=True, capture_output=True, text=True, timeout=20).stdout.strip()

    def write_receipt(self, **changes):
        receipt = dict(mode="debug", run=RUN, logger=f"ElishFrame15-{RUN}",
                       boot_utc=BOOT, etl=str(self.etl))
        receipt.update(changes)
        (self.result/"boot-started.json").write_text(json.dumps(receipt))

    def gate(self, **params):
        return self.call(
            "$proof=Invoke-R15DiskGate $env:DIR $env:RUN $env:BOOT -ReaderPath $env:READER; "
            "if ($proof) { $proof | ConvertTo-Json -Compress }", **params)

    def test_immutable_archives_and_prefixes(self):
        for run, logger, event_id in ARCHIVES:
            with self.subTest(run=run):
                source = HERE.parent/run/"live/result/frame.etl"
                receipt = dict(run=run, logger=logger, etl=str(source))
                output = self.call(
                    "$r=$env:RECEIPT | ConvertFrom-Json; "
                    "Read-R15FileProof $env:DIR $r $env:BOOT $env:READER 1MB | ConvertTo-Json -Compress",
                    RECEIPT=json.dumps(receipt))
                proof = json.loads(output)
                self.assertEqual(proof["event_id"], event_id)
                self.assertEqual(proof["provider"], "802ec45a-1e99-4b83-9920-87c98277ba9d")
                prefix = self.result/proof["proof_file"]
                with source.open("rb") as origin:
                    self.assertEqual(prefix.read_bytes(), origin.read(1024*1024))
                self.assertEqual(hashlib.sha256(prefix.read_bytes()).hexdigest(), proof["proof_sha256"].lower())
                prefix.unlink()

    def test_source_identity_and_damaged_files(self):
        source = HERE.parent/ARCHIVES[0][0]/"live/result/frame.etl"
        shutil.copyfile(source, self.etl)
        for fields in (dict(boot_utc="2001-01-01T00:00:00Z"), dict(mode="service"),
                       dict(run="b"*32), dict(etl=str(source)), dict(logger=ARCHIVES[0][1])):
            self.write_receipt(**fields)
            with self.subTest(fields=fields):
                self.assertEqual(self.gate(), "")
        self.write_receipt()
        self.assertEqual(self.gate(), "")  # correct receipt & location, foreign embedded logger
        self.etl.write_bytes(bytes(65536))
        self.assertEqual(self.gate(), "")
        self.assertFalse((self.result/"disk-proof.etl").exists())

    def test_live_file_before_stop(self):
        self.write_receipt()
        logger = f"ElishFrame15-{RUN}"
        signal = self.result/"finish"
        with subprocess.Popen([self.bins/"TestWriter.exe", self.etl, logger, signal],
                              stdout=subprocess.PIPE, text=True) as writer:
            try:
                self.assertEqual(writer.stdout.readline().strip(), "READY")
                self.assertIsNone(writer.poll())
                self.assertEqual(self.gate(), "")  # legitimate private event, wrong provider
                proof = json.loads(self.gate(READER=str(self.bins/"TestReader.exe")))
                self.assertIsNone(writer.poll())
                self.assertEqual(proof["event_id"], 123)
                self.assertEqual(proof["source_etl"], str(self.etl))
                self.assertEqual(proof["proof_bytes"], self.etl.stat().st_size)
            finally:
                signal.touch()
                self.assertEqual(writer.wait(timeout=10), 0)

    def test_interactive_capture_order_and_file_rotation(self):
        # Only the test provider reader, process launch, clock wait and live-session
        # query are stand-ins. Run the actual target scripts under Windows PowerShell.
        for case in ("same-file", "rotated", "recovery"):
            with self.subTest(case=case):
                trial = self.result/case/f"r15-{RUN}"
                out = trial/"result"
                out.mkdir(parents=True)
                for file in ("capture.ps1", "gate.ps1"):
                    shutil.copyfile(HERE/file, trial/file)
                shutil.copyfile(self.bins/"TestReader.exe", trial/"etl-proof-arm64.exe")
                probe = b"inert test probe"
                (trial/"frame-series-arm64.exe").write_bytes(probe)
                source = out/"frame.etl.0001"
                done = trial/"done"
                logger = f"ElishFrame15-{RUN}"
                with subprocess.Popen([self.bins/"TestWriter.exe", source, logger, done],
                                      stdout=subprocess.PIPE, text=True) as writer:
                    try:
                        self.assertEqual(writer.stdout.readline().strip(), "READY")
                        (out/"boot-started.json").write_text(json.dumps(dict(
                            mode="debug", run=RUN, logger=logger, boot_utc=BOOT, etl=str(source), utc=BOOT)))
                        wrapper = trial/"simulate.ps1"
                        wrapper.write_text(r'''
function Get-CimInstance {
    $boot=if ($env:CASE -eq 'recovery') {'2002-01-01T00:00:00Z'} else {$env:BOOT}
    [pscustomobject]@{ LastBootUpTime=[datetime]::Parse($boot) }
}
function Get-EtwTraceSession {
    param($Name,$ErrorAction)
    $file=if ($env:CASE -eq 'rotated') {'frame.etl.0002'} else {'frame.etl.0001'}
    [pscustomobject]@{ Name=$Name;LocalFilePath=(Join-Path "$PSScriptRoot/result" $file) }
}
function Get-Process {
    [pscustomobject]@{Id=543; SessionId=[Diagnostics.Process]::GetCurrentProcess().SessionId; ProcessName='dwm'; StartTime=[datetime]::Now}
}
function Stop-EtwTraceSession { Add-Content "$PSScriptRoot/order.txt" 'stop' }
function Start-Sleep { param($Milliseconds); if ($Milliseconds -gt 100000) { Add-Content "$PSScriptRoot/order.txt" 'hold' } }
function Start-Process {
    $out=Join-Path $PSScriptRoot 'result'
    foreach ($file in 'disk-proof.etl','disk-proof.json','started.json','dwm-before.json') {
        if (!(Test-Path "$out/$file")) { throw "Started probe before $file" }
    }
    Add-Content "$PSScriptRoot/order.txt" 'series'
    $child=[pscustomobject]@{ Id=333; ExitCode=0 }
    Add-Member -InputObject $child -MemberType ScriptMethod -Name WaitForExit -Value {return $true}
    $child
}
& "$PSScriptRoot/capture.ps1" -Run $env:RUN -ProbeSHA256 $env:PROBE
''', encoding="ascii")
                        env = dict(self.env, BOOT=BOOT, RUN=RUN, CASE=case, PROBE=hashlib.sha256(probe).hexdigest())
                        run = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", wrapper],
                                             env=env, capture_output=True, text=True, timeout=12)
                        if run.returncode:
                            self.fail(f"Wrapper failed: {run.stderr}")
                        if case == "recovery":
                            self.assertEqual(len(list(out.glob("logon-skipped-*.json"))), 1)
                            self.assertFalse((out/"series.claim").exists())
                            continue
                        if case == "rotated":
                            self.assertEqual((out/"exit.txt").read_text(), "1")
                            self.assertFalse((out/"started.json").exists())
                            self.assertEqual((trial/"order.txt").read_text().splitlines(), ["hold"])
                        else:
                            self.assertEqual((out/"exit.txt").read_text(), "0")
                            self.assertEqual((trial/"order.txt").read_text().splitlines(), ["series","hold","stop"])
                            receipt = json.loads((out/"started.json").read_text())
                            self.assertLessEqual(receipt["trace_started_utc"], receipt["logon_task_utc"])
                    finally:
                        done.touch()
                        self.assertEqual(writer.wait(timeout=10), 0)


if __name__ == "__main__":
    unittest.main()
