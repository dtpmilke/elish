"""Local synthetic capture tests. Never connects to KD or a device."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest

from capture import capture


class SyntheticTransport:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.anchor = dict(stop_count=7, break_since='2026-11-18T00:00:00Z',
                           cursor='1:0:123', module_incarnation='abc123',
                           owner='a'*32, session='b'*32, boot_id=123,
                           module_base=0xfffff8016a000000)
        self.calls = []
        self.raw = ''
        self.hook = None
        self.inspect_hook = None

    def inspect(self):
        state = {k: self.anchor[k] for k in ('boot_id', 'session', 'module_base',
                                           'module_incarnation', 'stop_count', 'break_since')}
        state.update(stop_id=self.anchor['break_since'], history_cursor=f'1:{len(self.raw)}:123',
                     hit_cursor=self.anchor['cursor'], raw_since_hit=self.raw,
                     stopped=True, pending=False, history_proven=True)
        if self.inspect_hook:
            self.inspect_hook(state)
        return state

    def send(self, command, ordinal, expected_blob_bytes, command_file):
        self.calls.append((command, ordinal, expected_blob_bytes))
        assert Path(command_file).read_text(encoding='ascii').strip() == command
        req = f'{ordinal:032x}'
        ack = f'__KD_ACK_{req}_END__'
        marker = re.findall(r'\.echo (\[HFI-(?:SOURCE-BOUND|SAVED-CALLER|PROPOSED-[^\]]+|END-PROOF)\])', command)[0]
        raw = marker+'\n'+ack+'\n'
        if ordinal in (1, 9):
            raw = marker+'\n'+''.join(f'{key}={value:x}\n' for key, value in {
                'pc': self.anchor['module_base']+0x2bec5c, 'w23': 0x102,
                'x21': 0xffff800000001000, 'x20': 0xffff800000003000,
                'x19': 0xffff800000004000, 'sp': 0xffff800000005000}.items())
            raw += 'ffff8000`00005008 fffff801`6a2bdc9c\n'+ack+'\n'
        if ordinal in (1, 4):
            raw += 'ffff8000`00004024 00000003\n'
        if ordinal == 4:
            raw += 'ffff8000`00005008 fffff801`6a2bdc9c\n'
        if expected_blob_bytes is not None:
            name = re.search(r'\.writemem (\S+) ', command)[1]
            data = bytearray(bytes([ordinal])*expected_blob_bytes)
            if ordinal == 3:
                data[0x24:0x28] = (3).to_bytes(4, 'little')
            (self.directory/name).write_bytes(data)
            raw += f'Writing {expected_blob_bytes:x} bytes.....\n'
        reply = dict(raw=raw, request_id=req, ack=ack, success=True,
                     sender=dict(RequestId=req, ExitCode=0, State='acknowledged',
                                 Consumed=True, TargetState='break', BootId=123,
                                 Errors=[], Ack=ack))
        if self.hook:
            self.hook(ordinal, reply)
        self.raw += reply['raw']
        return reply


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.kd = self.root/'kd'
        self.kd.mkdir()
        self.archive = self.root/'archive'
        self.transport = SyntheticTransport(self.kd)

    def run_capture(self):
        return capture(self.transport, self.transport.anchor, self.kd, self.archive)

    def test_nine_steps_six_blobs_and_archived_hashes(self):
        result = self.run_capture()
        self.assertEqual(result['status'], 'COMPLETE', result)
        self.assertEqual(len(self.transport.calls), 9)
        self.assertEqual(len(result['accepted_steps']), 9)
        self.assertEqual(len(result['blobs']), 6)
        blobs = list(self.archive.rglob('*.bin'))
        self.assertEqual(sorted(p.stat().st_size for p in blobs),
                         sorted([0x1c00, 0x38, 0x90, 0x100, 0x3000, 0x4000]))
        evidence = json.dumps(result)
        for blob in blobs:
            self.assertIn(hashlib.sha256(blob.read_bytes()).hexdigest(), evidence)
        for command, _, _ in self.transport.calls:
            self.assertNotRegex(command, r'(?i)(?:^|;)\s*(?:g|gc|gh|gn)\s*(?:;|$)')

    def test_raw_ack_must_be_standalone_exactly_once(self):
        for form in ('missing', 'embedded', 'duplicate'):
            with self.subTest(form=form), tempfile.TemporaryDirectory() as directory:
                self.archive = Path(directory)/'new'
                self.transport = SyntheticTransport(self.kd)
                def corrupt(ordinal, reply):
                    if ordinal == 1:
                        ack = reply['ack']
                        reply['raw'] = reply['raw'].replace(ack+'\n', {
                            'missing': '', 'embedded': 'echo '+ack+'\n',
                            'duplicate': ack+'\n'+ack+'\n'}[form])
                self.transport.hook = corrupt
                result = self.run_capture()
                self.assertEqual(result['status'], 'HOLD', result)
                self.assertEqual(len(self.transport.calls), 1)

    def test_guard_failure_stops_and_preserves_prior_blob(self):
        def fail(ordinal, reply):
            if ordinal == 3:
                reply['raw'] = '[HFI-U]\n'+reply['ack']+'\n'
        self.transport.hook = fail
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(len(self.transport.calls), 3)
        self.assertTrue(list(self.archive.rglob('hfi1-H.bin')))

    def test_short_blob_stops_without_advancing(self):
        def truncate(ordinal, reply):
            if ordinal == 2:
                (self.kd/'hfi1-H.bin').write_bytes(b'short')
        self.transport.hook = truncate
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(len(self.transport.calls), 2)

    def test_changed_stop_epoch_pending_or_lost_history_refused(self):
        changes = [dict(break_since='later'), dict(boot_id=124),
                   dict(session='c'*32), dict(module_incarnation='changed'),
                   dict(stopped=False), dict(pending=True), dict(history_proven=False)]
        for change in changes:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                self.archive = Path(directory)/'new'
                self.transport = SyntheticTransport(self.kd)
                self.transport.inspect_hook = lambda state: state.update(change)
                result = self.run_capture()
                self.assertEqual(result['status'], 'HOLD', result)
                self.assertEqual(self.transport.calls, [])

    def test_no_resume_between_steps(self):
        def resumed(state):
            if self.transport.calls:
                state['break_since'] = 'later'
                state['stop_id'] = '8:later'
        self.transport.inspect_hook = resumed
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(len(self.transport.calls), 1)

    def test_real_prompt_prefixes_accepted(self):
        self.transport.hook = lambda ordinal, reply: reply.update(
            raw='\n'.join('kd> kd> '+line for line in reply['raw'].splitlines())+'\n')
        result = self.run_capture()
        self.assertEqual(result['status'], 'COMPLETE', result)

    def test_failed_sender_or_debugger_error_stops(self):
        for kind in ('sender', 'kd-error'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                self.archive = Path(directory)/'new'
                self.transport = SyntheticTransport(self.kd)
                def fail(ordinal, reply):
                    if kind == 'sender':
                        reply['success'] = False
                    else:
                        reply['raw'] += 'Unable to read memory\n'
                self.transport.hook = fail
                result = self.run_capture()
                self.assertEqual(result['status'], 'HOLD', result)
                self.assertEqual(len(self.transport.calls), 1)

    def test_end_proof_changed_source_refused_with_six_blobs_preserved(self):
        def change(ordinal, reply):
            if ordinal == 9:
                reply['raw'] = reply['raw'].replace('x21=ffff800000001000', 'x21=ffff800000009000')
        self.transport.hook = change
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(len(result['accepted_steps']), 8)
        self.assertEqual(len(list(self.archive.rglob('*.bin'))), 6)

    def test_writemem_success_output_required(self):
        def remove_proof(ordinal, reply):
            if ordinal == 2:
                reply['raw'] = re.sub(r'Writing [^\n]+\n', '', reply['raw'])
        self.transport.hook = remove_proof
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(len(self.transport.calls), 2)

    def test_saved_caller_or_sequence_change_refused(self):
        for kind in ('caller', 'sequence', 'waiter-blob'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                self.archive = Path(directory)/'archive'
                self.kd = Path(directory)/'kd'; self.kd.mkdir()
                self.transport = SyntheticTransport(self.kd)
                def corrupt(ordinal, reply):
                    if ordinal == 4 and kind == 'caller':
                        reply['raw'] = reply['raw'].replace('fffff801`6a2bdc9c', 'fffff801`6a2bdc90')
                    elif ordinal == 4 and kind == 'sequence':
                        reply['raw'] = reply['raw'].replace('00000003', '00000004')
                    elif ordinal == 3 and kind == 'waiter-blob':
                        path=self.kd/'hfi1-waiter.bin'
                        data=bytearray(path.read_bytes()); data[0x24:0x28]=(4).to_bytes(4,'little')
                        path.write_bytes(data)
                self.transport.hook = corrupt
                result = self.run_capture()
                self.assertEqual(result['status'], 'HOLD', result)
                self.assertLessEqual(len(self.transport.calls), 4)

    def test_existing_archive_never_reused(self):
        self.archive.mkdir()
        marker = self.archive/'keep'
        marker.write_text('original')
        try:
            result = self.run_capture()
        except (ValueError, FileExistsError):
            pass
        else:
            self.assertEqual(result['status'], 'HOLD', result)
        self.assertEqual(marker.read_text(), 'original')
        self.assertEqual(self.transport.calls, [])

    def test_existing_blob_never_overwritten(self):
        path = self.kd/'hfi1-H.bin'
        path.write_bytes(b'original')
        result = self.run_capture()
        self.assertEqual(result['status'], 'HOLD', result)
        self.assertLessEqual(len(self.transport.calls), 1)
        self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
