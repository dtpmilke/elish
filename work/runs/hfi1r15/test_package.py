"""Exercise the actual staging/collection paths without opening a connection."""
import base64
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'hfi1r14'))
import host


class PackageTest(unittest.TestCase):
    def test_stage_verifies_the_uploaded_files_before_install(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / 'stage'
            commands = []

            def respond(command, **options):
                commands.append(command)
                run = host.session(out)
                if '-EncodedCommand ' in command[-1]:
                    check = base64.b64decode(command[-1].split()[-1]).decode('utf-16le')
                    for path in host.package_files(15):
                        self.assertIn(path.name, check)
                    return b'PACKAGE_VERIFIED\r\n'
                self.assertIn(f'-File "C:/Program Files/r15-{run}/install.ps1"', command[-1])
                return f'READY_TASK Elish-R15-{run} test-user'.encode()

            with patch.object(host.subprocess, 'run', side_effect=lambda cmd, **kw: commands.append(cmd)), \
                 patch.object(host.subprocess, 'check_output', side_effect=respond):
                host.stage(out, 15)
                host.collect(out, host.session(out), 15)

            installed = json.loads((out/'package-sha256.json').read_text())
            self.assertEqual(set(installed), {p.name for p in host.package_files(15)})
            self.assertEqual(installed[host.PROBE.name], host.PROBE_SHA256)
            self.assertEqual(commands[1][-1] + 'result', commands[-1][-2])
            self.assertTrue((out/'installed.txt').is_file())

    def test_refusal_collects_without_a_worker_snapshot(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            self.assertEqual(host.handle('NO_SERIES', out, 'a'*32, None, 15), (None, 1))
            self.assertFalse((out/'started.json').exists())
            with self.assertRaises(ValueError):
                host.handle('END 0', out, 'a'*32, None, 15)

    def test_collected_copy_must_match_the_verified_file(self):
        run = 'b'*32
        original = b'copied ETL bytes'
        proof = dict(run=run, logger=f'ElishFrame15-{run}', proof_bytes=len(original),
                     proof_sha256=hashlib.sha256(original).hexdigest())
        with TemporaryDirectory() as temp:
            out = Path(temp)
            (out/'disk-proof.json').write_text(json.dumps(proof))
            for content in (original, original[::-1]):
                def acquire(command, **kwargs):
                    result = command[-1]/'result'
                    result.mkdir()
                    (result/'disk-proof.json').write_text(json.dumps(proof))
                    (result/'disk-proof.etl').write_bytes(content)
                with patch.object(host.subprocess, 'run', side_effect=acquire):
                    if content == original:
                        host.collect(out, run, 15)
                    else:
                        with self.assertRaisesRegex(ValueError, 'differs'):
                            host.collect(out, run, 15)

    def test_start_and_reconnect_require_the_same_disk_evidence(self):
        run = 'a' * 32
        proof = dict(run=run, logger='ElishFrame15-'+run, boot_utc='2026-11-19T11:00:00Z',
                     source_etl='frame.etl.0001', event_id=17, proof_sha256='d'*64,
                     provider='802ec45a-1e99-4b83-9920-87c98277ba9d')
        started = dict(run=run, logger=proof['logger'], boot_utc=proof['boot_utc'], etl=proof['source_etl'],
                       event_id=17, disk_proof='disk-proof.json', desktop_session=1)
        with TemporaryDirectory() as temp:
            out = Path(temp)
            def send(kind, data):
                line = kind + ' ' + base64.b64encode(json.dumps(data).encode()).decode()
                return host.handle(line, out, run, None, 15)
            with self.assertRaises(FileNotFoundError):
                send('STARTED', started)
            with self.assertRaises(ValueError):
                send('PROOF', dict(proof, provider='unrelated'))
            for _ in range(2):
                send('PROOF', proof)
                send('STARTED', started)
            with self.assertRaises(ValueError):
                send('PROOF', dict(proof, event_id=99))
            with self.assertRaises(ValueError):
                send('STARTED', dict(started, etl='frame.etl.0002'))
