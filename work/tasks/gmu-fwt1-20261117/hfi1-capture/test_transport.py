"""Inert transport tests: no debugger, device, or subprocess is contacted."""
import importlib.util
import json
from pathlib import Path
import tempfile
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import transport


class Sender:
    def __init__(self, adapter):
        self.adapter = adapter
        self.extra = ''

    def _run(self, args, timeout):
        cfg = json.loads(Path(args[-1]).read_text())
        self.adapter.before = self.adapter.raw
        ack = '__KD_ACK_'+'a'*32+'_END__'
        self.adapter.raw += '>>> '+cfg['command']+'\n>>> .echo '+ack+'\nkd> '+ack+'\n'+self.extra
        return {'RequestId': 'a'*32, 'Ack': ack, 'ExitCode': 0, 'State': 'acknowledged',
                'Consumed': True, 'TargetState': 'break', 'BootId': 1}


class Adapter:
    def __init__(self):
        self.pins = SimpleNamespace(boot_id=1, session='session', module_base=0xfffff80000000000,
                                   kd_pid=12, wrapper_pid=13, wrapper_start_ticks=14,
                                   kd_start_ticks=15, kernel_base='kernel', tools_dir='unused', kd_dir='unused')
        self.raw = ''
        self.break_since = 'stop'
        self.sender = Sender(self)

    def _probe(self, **kwargs):
        return {'Status': {'Raw': {'BreakSinceUtc': self.break_since}}, 'LogPos': str(len(self.raw))}

    def _raw_interval(self, start, end):
        return self.raw[int(start):int(end)]

    def _confirmed(self, result, pre, post):
        return self._raw_interval(pre['LogPos'], post['LogPos'])


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name)
        self.adapter = Adapter()
        self.anchor = dict(boot_id=1, session='session', module_base=self.adapter.pins.module_base,
                           owner='a'*32, cursor='0', module_incarnation='incarnation', break_since='stop')
        self.tr = transport.RealTransport(self.adapter, self.anchor, self.output,
                                          cwd_reader=lambda pid: self.output)

    def send(self):
        step = self.tr._plan[self.tr._ordinal-1]
        command_file = self.output / f"{step['ordinal']}.kd"
        command_file.write_text(step['command']+'\n', encoding='ascii')
        return self.tr.send(step['command'], step['ordinal'], step['expected_blob_bytes'], command_file)

    def test_owned_request_accepts_prompt_output(self):
        self.assertTrue(self.send()['success'])
        self.assertTrue(self.tr.inspect()['history_proven'])

    def test_extra_resume_rejected_and_latched(self):
        self.adapter.sender.extra = '>>> g\n'
        with self.assertRaises(transport.TransportError):
            self.send()
        self.assertTrue(self.tr.pending)
        with self.assertRaises(transport.TransportError):
            self.tr.inspect()

    def test_extra_ack_echo_rejected(self):
        self.adapter.sender.extra = '>>> .echo __KD_ACK_'+'b'*32+'_END__\n'
        with self.assertRaises(transport.TransportError):
            self.send()

    def test_history_rejects_foreign_request_between_steps(self):
        self.send()
        self.adapter.raw += '>>> r pc\n'
        with self.assertRaises(transport.TransportError):
            self.tr.inspect()

    def test_changed_break_and_cwd_rejected_before_publish(self):
        self.adapter.break_since = 'new stop'
        with self.assertRaises(transport.TransportError):
            self.send()
        self.assertFalse(self.tr.pending)
        self.adapter.break_since = 'stop'
        self.tr.cwd_reader = lambda pid: self.output.parent
        with self.assertRaises(transport.TransportError):
            self.tr.inspect()

    def test_arbitrary_command_rejected(self):
        with self.assertRaises(transport.TransportError):
            self.tr.send('g', 1, None, self.output/'ignored')
        self.assertFalse(self.tr.pending)

    def test_queue_script_gates_before_send_and_never_continues(self):
        script = transport.QUEUE_SCRIPT
        self.assertLess(script.index('Enter-KdSendQueue'), script.index('Send-KdOne'))
        self.assertLess(script.index('BreakSinceUtc'), script.index('Send-KdOne'))
        self.assertIn("$r.Mode='Stay'", script)
        self.assertNotIn('-Continue', script)
        self.assertIn('Exit-KdSendQueue $q', script)

    def test_real_process_helper_rejects_nonzero_and_timeout(self):
        path = Path(transport.__file__).resolve().parent.parent/'hfi-kd-adapter'/'host_adapter.py'
        spec = importlib.util.spec_from_file_location('capture_transport_host_test', path)
        host = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = host
        spec.loader.exec_module(host)
        sender = host.PowerShellSender(self.adapter.pins, execute=True)
        with patch.object(host.subprocess, 'run', return_value=SimpleNamespace(stdout='{}', stderr='sender failed', returncode=2)):
            with self.assertRaises(host.model.Refusal):
                sender._run(['-File', 'inert.ps1'], 2)
        with patch.object(host.subprocess, 'run', side_effect=host.subprocess.TimeoutExpired('inert', 2)):
            with self.assertRaises(host.model.Refusal):
                sender._run(['-File', 'inert.ps1'], 2)


if __name__ == '__main__':
    unittest.main()
