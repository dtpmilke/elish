"""Verify r14 against the actual r13 command range and real baseline/fatal wait stacks."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import worker

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent/'hfi1r13/live-01/kd'
SOURCE = HERE/'r13-replay/REDACTED.log'
RUN = 'a'*32
IDENTITY = dict(run=RUN, logger='ElishFrame14-'+RUN, desktop_session=1, csrss_pid=240)
ADDRESS = 'ffffa98cd95ad300'


def actual_report():
    receipt = worker.load(ARCHIVE/'REDACTED.json')
    raw = SOURCE.read_bytes()
    start, end = [int(receipt[k].split(':')[1]) for k in ('LogPos','LogPosEnd')]
    assert len(raw) == end-start
    with TemporaryDirectory() as d:
        directory = Path(d)
        (directory/'out.gen').write_text(receipt['LogPos'].split(':')[0])
        with (directory/'out.log').open('wb') as log:
            log.seek(start)
            log.write(raw)
        text = worker.full_output(directory, receipt, '!process 0 6 csrss.exe')
    processes = re.split(r'(?m)(?=^\s*(?:\d+: kd>\s*)?PROCESS\s+ffff)', text)
    desktop = next(p for p in processes if 'Cid: 00f0 ' in p)
    candidates = worker.process_candidates(desktop, 240, 1)
    base = worker.load(ARCHIVE/f'baseline-thread-{ADDRESS}.json')['Output']
    fatal = worker.load(ARCHIVE/'postmortem.json')[0]['Output']
    ready = worker.load(ARCHIVE.parent/'ready.txt')
    timing = worker.load(ARCHIVE/'baseline-timing.json')
    return dict(receipt_request_id=receipt['RequestId'], saved_range_sha256=hashlib.sha256(raw).hexdigest(),
                range_bytes=len(raw), summary_characters=len(receipt['Output']),
                summary_truncated=receipt['Output'].rstrip().endswith('...[cut]'),
                worker_in_short_receipt='cdd!PresentWorkerThread' in receipt['Output'],
                full_text_start_label_offset=text.index('Win32 Start Address cdd!PresentWorkerThread'),
                desktop_csrss_pid=240, candidates=candidates,
                baseline=worker.classify_thread(base, ADDRESS,240), fatal=worker.classify_thread(fatal, ADDRESS,240),
                baseline_pause_to_ready_seconds=round((datetime.fromisoformat(ready['ready_utc'])-
                            datetime.fromisoformat(timing['confirmed_utc'])).total_seconds(),3))


class WorkerTests(unittest.TestCase):
    def test_actual_r13(self):
        summary = actual_report()
        self.assertEqual(summary['range_bytes'],75917)
        self.assertTrue(summary['summary_truncated'])
        self.assertFalse(summary['worker_in_short_receipt'])
        self.assertEqual(summary['candidates'],[ADDRESS])
        self.assertEqual(summary['baseline']['cid'],summary['fatal']['cid'])
        self.assertEqual(summary['baseline']['wait_objects'],summary['fatal']['wait_objects'])
        self.assertEqual((summary['baseline']['context_switches'],summary['fatal']['context_switches']),(97,122))
        self.assertGreater(summary['baseline_pause_to_ready_seconds'],390)

    def test_wrong_process_and_too_many_unnamed_threads(self):
        header = 'PROCESS ffff000000000010\n SessionId: 1 Cid: 00f0\n Image: csrss.exe\n'
        threads = '\n'.join(f'THREAD ffff00000000000{i} Cid 00f0.000{i} Teb: 0' for i in range(1,5))
        with self.assertRaisesRegex(ValueError,'4 worker candidates'):
            worker.process_candidates(header+threads,240,1)
        with self.assertRaisesRegex(ValueError,'identity'):
            worker.process_candidates(header+threads,241,1)

    def test_skip_when_pid_unknown(self):
        with TemporaryDirectory() as d:
            class Sim:
                out, started, pin, fatal = Path(d), time.monotonic(), (2,), False
                def state(self):
                    return dict(State='running',FatalPhase=0)
            result = worker.observe(Sim(),None,RUN)
            self.assertEqual(result['target_disposition'],'untouched')

    def test_budget_reserved_for_continue(self):
        fake = worker.KD.__new__(worker.KD)
        fake.deadline, fake.fatal = time.monotonic()+7, False
        with self.assertRaises(TimeoutError):
            fake.call('kd-send',[],'unused',8)

    def test_failed_read_resumes_only_own_stop(self):
        class Sim:
            fatal, pin = False,(2,)
            phase = 'running'
            def state(self):
                return dict(State=self.phase,FatalPhase=0)
            def call(self,tool,args,name,limit,cleanup=False):
                if tool == 'kd-break':
                    self.phase = 'break'
                    return 0,dict(Code='ok')
                assert args == ['-Continue'] and cleanup
                self.phase = 'running'
                return 3,dict(BootId=2,Consumed=True,Errors=[],TargetState='running',State='dispatched_not_completed')
        with TemporaryDirectory() as d, patch.object(worker,'collect',side_effect=TimeoutError('budget')):
            sim = Sim()
            sim.out, sim.started = Path(d), time.monotonic()
            self.assertEqual(worker.observe(sim,IDENTITY,RUN)['target_disposition'],'resumed')
            sim.phase='break'
            self.assertEqual(worker.observe(sim,IDENTITY,RUN)['target_disposition'],'untouched')

    def test_fatal_without_logger_preserves_crash(self):
        class Sim:
            fatal, pin = True,(2,)
            def state(self):
                return dict(State='target_fatal',FatalCollected=True,FatalFile='')
            def read(self,cmd,name):
                assert cmd == '!wmitrace.strdump'
                return worker.load(ARCHIVE/'postmortem.json')[1]['Output']
        with TemporaryDirectory() as d:
            sim = Sim()
            sim.out, sim.started=Path(d),time.monotonic()
            result = worker.observe(sim,None,RUN)
            self.assertEqual(result['target_disposition'],'fatal_held')
            self.assertIn('found 0',result['errors'][0])
            self.assertFalse((sim.out/'resident.etl').exists())


if __name__ == '__main__':
    unittest.main()
