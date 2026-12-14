import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from host import handle


class HostProtocol(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.run = 'f' * 32
        self.calls = 0

    def emit(self, kind, data):
        line = kind + ' ' + base64.b64encode(data).decode()
        def take():
            self.calls += 1
            return dict(target_disposition='resumed')
        return handle(line, self.out, self.run, take)

    def started(self):
        identity = dict(run=self.run, logger='ElishFrame14-'+self.run, desktop_session=1, csrss_pid=440)
        self.emit('STARTED', json.dumps(identity).encode())

    def test_trace_and_success_do_not_break(self):
        self.started()
        self.assertEqual(handle('END 0', self.out, self.run, None), (None, 0))
        self.assertEqual(self.calls, 0)

    def test_one_fresh_gap_one_snapshot(self):
        self.started()
        self.assertEqual(self.emit('GAP', b'frame=18'), ('RELEASE', None))
        self.assertEqual(self.emit('GAP', b'frame=18'), ('INCOMPLETE', None))
        self.assertEqual(self.calls, 1)

    def test_late_relay_and_missing_identity(self):
        with self.assertRaises(ValueError):
            self.emit('GAP', b'frame=22')
        self.started()
        self.assertEqual(self.emit('LATE', b'frame=22'), (None, None))
        self.assertEqual(self.calls, 0)
