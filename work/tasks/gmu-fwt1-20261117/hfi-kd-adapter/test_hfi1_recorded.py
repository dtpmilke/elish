"""Offline regression against retained HFI1 bytes; never probes live KD."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock
import threading
from host_adapter import (RealKdAdapter, PowerShellSender, Pins, model,
                          kd_output_lines, extension_load_command)

RUN = Path(__file__).resolve().parents[3] / 'runs/hfi1'

class RecordedHfi1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = (RUN/'kd-final.log').read_bytes()
        cls.pins = Pins(**json.loads((RUN/'runtime.json').read_text()))
        cls.receipt = json.loads((RUN/'final-breakpoints.json').read_text(encoding='utf-8-sig'))
        manifest = json.loads((RUN/'evidence-manifest.json').read_text())
        for name in ('kd-final.log', 'runtime.json', 'final-breakpoints.json', 'final-entry-probe.json', 'runtime-probe.json'):
            row = next(x for x in manifest if x['path'] == name)
            assert hashlib.sha256((RUN/name).read_bytes()).hexdigest() == row['sha256']

    def replay(self, receipt=None, transform=None, bootstrap=False):
        receipt = dict(receipt or self.receipt)
        start, end = receipt['LogPos'].split(':'), receipt['LogPosEnd'].split(':')
        raw = self.log[int(start[1]):int(end[1])].decode('utf-8')
        if transform: raw = transform(raw)
        # Copy the interval into an isolated real file so creation/generation/
        # cursor checks run normally. Historical file identities cannot be reused.
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/'out.log'; log.write_bytes(raw.encode())
            (Path(tmp)/'out.gen').write_text(start[0])
            birth = log.stat().st_birthtime_ns
            prefix, suffix = start[0]+':', ':'+str(621355968000000000+birth//100)
            receipt['LogPos'] = prefix+'0'+suffix
            receipt['LogPosEnd'] = prefix+str(log.stat().st_size)+suffix
            from dataclasses import replace
            adapter = RealKdAdapter.__new__(RealKdAdapter)
            adapter.pins = replace(self.pins, kd_dir=tmp)
            if bootstrap:
                pre=json.loads((RUN/'runtime-probe.json').read_text(encoding='utf-8-sig'))
                post=json.loads((RUN/'final-entry-probe.json').read_text(encoding='utf-8-sig'))
                pre['LogPos'],post['LogPos']=receipt['LogPos'],receipt['LogPosEnd']
                adapter._lock=threading.Lock()
                adapter.pending=False
                adapter.identity=model.Identity(str(self.pins.boot_id),self.pins.module_base,self.pins.session,'UNVERIFIED')
                adapter._probe=Mock(side_effect=[pre,post])
                adapter._write=Mock()
                adapter.now=lambda: 100
                adapter._stage_budget=lambda seconds: seconds
                adapter.sender=Mock()
                adapter.sender.send.return_value=receipt
                result=adapter.bootstrap()
                adapter.sender.send.assert_called_once_with(extension_load_command(self.pins.extension_path),8.0)
                self.assertFalse(adapter.pending)
                self.assertTrue(result.stopped)
                return raw
            return adapter._confirmed(receipt, {'LogPos':receipt['LogPos']}, {'LogPos':receipt['LogPosEnd']})

    def test_real_sender_receipt_and_raw_prompt_ack(self):
        raw = self.replay()
        self.assertIn('7: kd>', raw)
        self.assertEqual(kd_output_lines(raw).count(self.receipt['Ack']), 1)

    def test_recorded_load_ack_double_prompt(self):
        # Bootstrap failed before persisting its sender envelope. Use the exact
        # archived raw output, with an explicitly reconstructed envelope only.
        req='fd9660e13f8b4a0c81ba61aaf0492283'
        ack=f'__KD_ACK_{req}_END__'
        line=next(x for x in self.log.decode().splitlines() if x.startswith('7: kd> 7: kd> '+ack))
        receipt=dict(self.receipt, RequestId=req, Ack=ack)
        self.assertEqual(kd_output_lines(self.replay(receipt, lambda raw:line+'\n')), [ack])

    def test_bootstrap_with_recorded_load_output_and_saved_probes(self):
        req='fd9660e13f8b4a0c81ba61aaf0492283'
        ack=f'__KD_ACK_{req}_END__'
        line=next(x for x in self.log.decode().splitlines() if x.startswith('7: kd> 7: kd> '+ack))
        self.replay(dict(self.receipt, RequestId=req, Ack=ack), lambda raw:line+'\n', bootstrap=True)

    def test_recorded_ack_mutations_refused(self):
        ack=self.receipt['Ack']
        mutations=[lambda raw: raw.replace(ack,'__KD_ACK_'+'0'*32+'_END__'),
                   lambda raw: raw+'\n7: kd> '+ack+'\n',
                   lambda raw: '>>> .echo '+ack+'\n',
                   lambda raw: '7: kd> .echo '+ack+'\n',
                   lambda raw: 'untrusted '+ack+'\n',
                   lambda raw: '7: kd> '+ack+' extra\n']
        for transform in mutations:
            with self.subTest(transform=transform), self.assertRaises(model.Refusal):
                self.replay(transform=transform)

    def test_recorded_envelope_mutations_refused(self):
        for key,value in [('BootId',2),('Consumed',False),('State','pending'),('TargetState','running'),('Errors',['failed']),('RequestId','0'*32)]:
            with self.subTest(key=key), self.assertRaises(model.Refusal):
                self.replay(dict(self.receipt, **{key:value}))

    def test_path_matches_successful_recorded_load(self):
        command=extension_load_command(self.pins.extension_path)
        self.assertIn(('>>> '+command+'\r\n').encode(), self.log)
        self.assertNotIn('\\',command)
        for extra in ('\n','\r','\0',';','"'):
            with self.subTest(extra=extra), self.assertRaises(model.Refusal):
                extension_load_command(self.pins.extension_path+extra)

    def test_child_environment_and_local_hash_command(self):
        # Actual Windows PowerShell, only hashes a local retained file. No
        # runtime_probe, sender script, C:/kd or device command is invoked.
        sender=PowerShellSender(self.pins, execute=True)
        before=os.environ.get('PSModulePath')
        with patch.dict(os.environ, {'PSModulePath':str(RUN/'nonexistent-pwsh-modules')}):
            result=sender._run(['-Command', "Get-FileHash -LiteralPath '"+str(RUN/'kd-final.log')+"' -Algorithm SHA256 | Select-Object Hash | ConvertTo-Json -Compress"], 10)
            self.assertEqual(os.environ['PSModulePath'],str(RUN/'nonexistent-pwsh-modules'))
        self.assertEqual(os.environ.get('PSModulePath'),before)
        self.assertEqual(result['Hash'].lower(),hashlib.sha256(self.log).hexdigest())

    def test_subprocess_failure_reports_stderr(self):
        sender=PowerShellSender(self.pins, execute=True)
        with patch('host_adapter.subprocess.run',return_value=subprocess.CompletedProcess([],1,'',"Get-FileHash not recognized")):
            with self.assertRaisesRegex(model.Refusal,'Get-FileHash not recognized'):
                sender._run([],2)

if __name__=='__main__': unittest.main()
