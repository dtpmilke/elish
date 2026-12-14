"""Run r14 target scripts under Windows PowerShell with local ETW/task/probe stand-ins."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
RUN = '0123456789abcdef0123456789abcdef'
SHELL = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


class Logon(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / ('r14-' + RUN)
        self.root.mkdir()
        for name in ('install.ps1', 'capture.ps1', 'relay.ps1'):
            shutil.copy2(HERE / name, self.root)
        self.out = self.root / 'result'
        data = b'probe replaced by Start-Process stand-in'
        (self.root / 'frame-series-arm64.exe').write_bytes(data)
        self.digest = hashlib.sha256(data).hexdigest()
        self.env = dict(os.environ, PSModulePath=str(SHELL.parent / 'Modules'))
        self.command = [str(SHELL), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File']
        (self.root / 'simulate.ps1').write_text(r'''
param($Run,$Hash,$Case)
$ErrorActionPreference = 'Stop'
function bcdedit.exe {
    if (($args -join ' ') -ne '/enum {current} /v') {throw 'Expected read-only active boot query'}
    $global:LASTEXITCODE = 0
    if ($Case -like 'kernel-*') { $global:LASTEXITCODE = 1; return }
    if ($Case -eq 'service') { 'identifier {aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb}' }
    else { 'identifier {69680f4d-d8d9-11f1-a795-000000005aad}' }
}
function Get-ItemProperty {
    param($LiteralPath,$Name)
    $mode = if ($Case -eq 'kernel-service') {'NODEBUG'} else {'DEBUG DEBUGPORT=NET'}
    [pscustomobject]@{SystemStartOptions=" TESTSIGNING  BOOTLOG  $mode  NOVGA"}
}
function logman.exe {
    $name = $args[1]
    if ($args[0] -eq 'create') {$name=$args[2]}
    if ($name -ne "ElishFrame14-$Run") {throw 'Wrong logger'}
    Add-Content "$PSScriptRoot/order.txt" $args[0]
    $global:LASTEXITCODE = if ($Case -eq 'failure' -and $args[0] -eq 'query') {1} else {0}
}
function Get-Process {
    param($Name,$ErrorAction)
    [pscustomobject]@{Id=314;SessionId=[Diagnostics.Process]::GetCurrentProcess().SessionId;ProcessName=$Name;StartTime=[DateTime]::Now}
}
function Start-Sleep {
    param($Seconds,$Milliseconds)
    if ($Milliseconds -ge 2000) {
        Add-Content "$PSScriptRoot/order.txt" "hold $Milliseconds"
    } elseif ($Milliseconds) { [Threading.Thread]::Sleep($Milliseconds) }
}
function Start-Process {
    $out = Join-Path $PSScriptRoot 'result'
    if (!(Test-Path "$out/started.json") -or !(Test-Path "$out/dwm-before.json")) { throw 'Probe too early' }
    Add-Content "$PSScriptRoot/order.txt" 'probe'
    $child = [pscustomobject]@{Id=333;ExitCode=0}
    if ($Case -eq 'gap') {
        $marker = "reason=deadline frame=1 detected_qpc=$([Diagnostics.Stopwatch]::GetTimestamp()) qpc_frequency=$([Diagnostics.Stopwatch]::Frequency)"
        [IO.File]::WriteAllText("$out/first-gap.tmp",$marker)
        [IO.File]::Move("$out/first-gap.tmp","$out/first-gap.txt")
        $child.ExitCode = 2
    }
    Add-Member -InputObject $child -MemberType ScriptMethod -Name WaitForExit -Value {
        if ($Case -eq 'gap') {
            $clock = [Diagnostics.Stopwatch]::StartNew()
            while (![IO.File]::Exists("$PSScriptRoot/result/observer.done") -and $clock.Elapsed.TotalSeconds -lt 6) {
                [Threading.Thread]::Sleep(25)
            }
        }
        return $true
    }
    $child
}
& "$PSScriptRoot/capture.ps1" -Run $Run -ProbeSHA256 $Hash
exit $LASTEXITCODE
''', encoding='ascii')

    def capture(self, case):
        return [*self.command, str(self.root/'simulate.ps1'), RUN, self.digest, case]

    def relay(self):
        return [*self.command, str(self.root/'relay.ps1'), '-Run', RUN]

    def test_no_host_required_and_restart_preserves_files(self):
        subprocess.run(self.capture('success'), check=True, env=self.env, timeout=12)
        log = self.root/'order.txt'
        order = log.read_text().splitlines()
        self.assertEqual(order[:3], ['create', 'query', 'probe'])
        self.assertEqual(order[-1], 'stop')
        self.assertRegex(order[3], r'^hold 1[45][0-9]{4}$')
        data = (self.out/'started.json').read_bytes()
        subprocess.run(self.capture('success'), check=True, env=self.env, timeout=12)
        self.assertEqual(log.read_text().splitlines(), order)
        self.assertEqual((self.out/'started.json').read_bytes(), data)
        record = json.loads(data)
        self.assertEqual((record['run'], record['csrss_pid']), (RUN, 314))
        providers = (self.out/'providers.txt').read_text()
        self.assertIn('0x8000041 5', providers)
        self.assertEqual(len(providers.splitlines()), 6)

    def test_unavailable_bcd_uses_active_kernel_options(self):
        subprocess.run(self.capture('kernel-service'), env=self.env, timeout=8)
        self.assertFalse(self.out.exists())
        subprocess.run(self.capture('kernel-debug'), env=self.env, timeout=12, check=True)
        data = json.loads((self.out/'started.json').read_bytes())
        self.assertEqual(data['boot_evidence'], 'kernel_start_options')

    def test_fresh_gap_and_late_reconnection(self):
        relay = subprocess.Popen(self.relay(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, env=self.env)
        capture = subprocess.Popen(self.capture('gap'), env=self.env)
        try:
            output, err = relay.communicate(input='INCOMPLETE\n', timeout=15)
            self.assertEqual(relay.returncode, 0, err)
            self.assertEqual(capture.wait(timeout=8), 2)
            lines = output.splitlines()
            self.assertEqual([s.split()[0] for s in lines], ['STARTED', 'GAP', 'END'])
            self.assertEqual(base64.b64decode(lines[1].split()[1]), (self.out/'first-gap.txt').read_bytes())
            self.assertEqual(lines[-1], 'END 2')
            replay = subprocess.run(self.relay(), capture_output=True, text=True, check=True,
                                    env=self.env, timeout=8)
            self.assertEqual([s.split()[0] for s in replay.stdout.splitlines()], ['STARTED', 'LATE', 'END'])
            self.assertEqual((self.out/'observer.done').read_text(), 'INCOMPLETE')
        finally:
            for child in (capture, relay):
                if child.poll() is None:
                    child.kill()
                    child.wait()

    def test_failed_query_saves_error_skips_probe_and_stops_session(self):
        self.assertEqual(subprocess.run(self.capture('failure'), env=self.env, timeout=12).returncode, 1)
        self.assertFalse((self.out/'started.json').exists())
        self.assertEqual((self.root/'order.txt').read_text().splitlines(), ['create', 'query', 'stop'])
        self.assertIn('query exit 1', (self.out/'capture-error.txt').read_text())

    def test_recovery_logon_cannot_consume_unstarted_run(self):
        subprocess.run(self.capture('service'), env=self.env, check=True, timeout=8)
        self.assertFalse(self.out.exists())
        self.assertFalse((self.root/'order.txt').exists())
        skip, = list(self.root.glob('skipped-boot-*.json'))
        self.assertEqual(json.loads(skip.read_text(encoding='utf-8-sig'))['active_boot'],
                         '{aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb}')
        subprocess.run(self.capture('success'), env=self.env, check=True, timeout=8)
        self.assertTrue((self.out/'started.json').exists())

    def test_registers_exact_user_logon_task_offline(self):
        mock = self.root / 'tasktest.ps1'
        mock.write_text(r'''
param($Run,$Hash)
$ErrorActionPreference='Stop'
function New-ScheduledTaskPrincipal {param($UserId,$LogonType,$RunLevel)
    if($UserId -ne [Security.Principal.WindowsIdentity]::GetCurrent().Name -or $LogonType -ne 'Interactive' -or $RunLevel -ne 'Highest'){throw 'principal'}
    'principal'
}
function New-ScheduledTaskTrigger {param([switch]$AtLogOn,$User)
    if(!$AtLogOn -or $User -ne [Security.Principal.WindowsIdentity]::GetCurrent().Name){throw 'trigger'}
    'logon'
}
function New-ScheduledTaskSettingsSet {param([switch]$AllowStartIfOnBatteries,[switch]$DontStopIfGoingOnBatteries,$MultipleInstances) 'settings'}
function New-ScheduledTaskAction {param($Execute,$Argument)
    if($Execute -ne 'powershell.exe' -or !$Argument.Contains('capture.ps1') -or !$Argument.Contains($Run) -or !$Argument.Contains($Hash)){throw 'action'}
    'capture'
}
function Register-ScheduledTask {param($TaskName,$Action,$Trigger,$Settings,$Principal)
    if ($Trigger -ne 'logon' -or $Action -ne 'capture' -or $TaskName -ne "Elish-R14-$Run" -or $Principal -ne 'principal'){throw 'registration'}
    [pscustomobject]@{TaskName=$TaskName}
}
& "$PSScriptRoot/install.ps1" -Run $Run -ProbeSHA256 $Hash
''', encoding='ascii')
        p = subprocess.run([*self.command, str(mock), RUN, self.digest], env=self.env,
                           check=True, capture_output=True, text=True)
        self.assertIn('READY_TASK Elish-R14-' + RUN, p.stdout)


if __name__ == '__main__':
    unittest.main()
