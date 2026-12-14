import importlib.util
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("r13_runner", Path(__file__).with_name("run.py"))
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class RelayTests(unittest.TestCase):
    def test_powershell_capture_and_relay_with_local_simulated_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            remote = base / "device"
            remote.mkdir()
            host = base / "host"
            host.mkdir()
            for file in ("relay.ps1", "capture.ps1"):
                shutil.copy(runner.HERE / file, remote)
            binary = remote / "frame-series-arm64.exe"
            subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            runner.HERE / "probe/build.ps1", "-Arch", "x64", "-OutFile", binary],
                           check=True, stdout=subprocess.DEVNULL,
                           env={**os.environ, "PSModulePath": str(Path(os.environ["SystemRoot"]) /
                                "System32/WindowsPowerShell/v1.0/Modules")})
            digest = hashlib.sha256(binary.read_bytes()).hexdigest()
            stub = remote / "simulate.ps1"
            stub.write_text(r"""
param($Hash)
$ErrorActionPreference='Stop'
$run='0123456789abcdef0123456789abcdef'
function New-ScheduledTaskPrincipal {}
function New-ScheduledTaskAction { param($Execute,$Argument)
    if (!$Argument.Contains($Hash) -or !$Argument.Contains($run)) {throw 'Task binding failed'}
}
function New-ScheduledTaskSettingsSet {}
function Register-ScheduledTask {}
function Unregister-ScheduledTask {param($TaskName,[switch]$Confirm)}
function Start-ScheduledTask {
    $fakeRecorder = Join-Path $PSScriptRoot 'fake-recorder.ps1'
    $global:child = Start-Process powershell.exe -PassThru -RedirectStandardError "$PSScriptRoot/errors.txt" -WindowStyle Hidden -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" {1} {2}' -f $fakeRecorder,$Hash,$run)
}
& "$PSScriptRoot/relay.ps1" -Run $run -ProbeSHA256 $Hash
$child.WaitForExit()
""", encoding="ascii")
            (remote / "fake-recorder.ps1").write_text(r"""
param($Hash,$Run)
$ErrorActionPreference='Stop'
$env:PSModulePath="$PSHOME\Modules"
function logman.exe {
    $global:LASTEXITCODE = 0
    Add-Content "$PSScriptRoot/order.txt" $args[0]
}
function Start-Sleep {param($Seconds,$Milliseconds)
    if ($Milliseconds) {[Threading.Thread]::Sleep($Milliseconds)}
}
function Get-Process { [pscustomobject]@{Id=3; SessionId=1; ProcessName='dwm'; StartTime=[datetime]::Now} }
function Start-Process {
    if (!(Test-Path "$PSScriptRoot/result/dwm-before.json")) {throw 'Missing baseline'}
    Add-Content "$PSScriptRoot/order.txt" 'probe'
    [IO.File]::WriteAllText("$PSScriptRoot/result/first-gap.txt",'frame=12')
    $fake=[pscustomobject]@{Id=42; ExitCode=2}
    Add-Member -InputObject $fake -MemberType ScriptMethod -Name WaitForExit -Value {return $true}
    $fake
}
& "$PSScriptRoot/capture.ps1" -Directory "$PSScriptRoot/result" -Run $Run -ProbeSHA256 $Hash
""", encoding="ascii")
            watch = ("from pathlib import Path\nimport time\n"
                     "while not Path('first-gap.txt').exists(): time.sleep(.01)\n"
                     "assert Path('first-gap.txt').read_bytes()==b'frame=12'")
            with subprocess.Popen([sys.executable, "-c", watch], cwd=host) as watcher:
                with subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                       "-File", stub, digest], text=True, stdout=subprocess.PIPE,
                                      stdin=subprocess.PIPE) as relay:
                    try:
                        self.assertEqual(runner.observe(relay, watcher, host, timeout=18), 2)
                        self.assertEqual(relay.wait(timeout=5), 0)
                        self.assertEqual((remote/"order.txt").read_text().splitlines(), ["create", "probe", "stop"])
                        self.assertTrue((remote/"result/observer.done").exists())
                    except Exception:
                        if (remote/"errors.txt").exists():
                            print((remote/"errors.txt").read_text(errors="replace"), file=sys.stderr)
                        raise
                    finally:
                        if watcher.poll() is None:
                            watcher.kill()
                        if relay.poll() is None:
                            relay.kill()

    def simulate(self, target, watch, check):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            with subprocess.Popen([sys.executable, "-c", watch], cwd=out) as watcher:
                with subprocess.Popen([sys.executable, "-u", "-c", target], cwd=out,
                                      text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as relay:
                    try:
                        check(out, relay, watcher)
                    finally:
                        if relay.poll() is None:
                            relay.kill()
                        if watcher.poll() is None:
                            watcher.kill()

    def test_first_gap_acknowledged_after_snapshot(self):
        watch = """
from pathlib import Path
import time
while not Path('first-gap.txt').exists(): time.sleep(.01)
assert Path('first-gap.txt').read_bytes() == b'frame=12'
Path('snapshot').touch()
"""
        target = """
from pathlib import Path
print('GAP ZnJhbWU9MTI=')
assert input() == 'RELEASE'
assert Path('snapshot').exists()
print('END 2')
"""
        def check(out, relay, watcher):
            self.assertEqual(runner.observe(relay, watcher, out, timeout=4), 2)
            self.assertFalse((out / "kd-error.txt").exists())
        self.simulate(target, watch, check)

    def test_done_without_gap(self):
        def check(out, relay, watcher):
            self.assertEqual(runner.observe(relay, watcher, out, timeout=4), 0)
            self.assertFalse((out / "first-gap.txt").exists())
        self.simulate("print('END 0')", "import time; time.sleep(15)", check)

    def test_lost_relay_is_incomplete(self):
        def check(out, relay, watcher):
            with self.assertRaisesRegex(RuntimeError, "without capture result"):
                runner.observe(relay, watcher, out, timeout=4)
        self.simulate("pass", "import time; time.sleep(15)", check)


if __name__ == "__main__":
    unittest.main()
