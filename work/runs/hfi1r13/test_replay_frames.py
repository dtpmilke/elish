"""Regression checks with real r12 payloads and single-field evidence substitutions."""
import json
import unittest

import replay_frames as replay


class FrameIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live = replay.RUNS/'hfi1r12/live'
        cls.rows = list(replay.read_xml(live/'frame.xml'))
        stored = json.loads((live/'frame-result.json').read_text(encoding='utf-8-sig'))
        cls.output = replay.only(call for call in stored['display']['mpo_calls']
                                 if call['start'] == stored['display']['selected_output'])
        cls.proof = replay.select_etw(cls.rows, cls.output, 13288, 0x2b12ca68a)
        cls.trace = replay.r12.read_text(live/'trace.log')
        cls.meta = json.loads(replay.r12.read_text(live/'meta.json'))

    def test_substituted_vsync_qpc(self):
        proof = replay.select_etw(self.rows, self.output, 13288, 0x2b12ca68b)
        self.assertEqual(proof['present_id'], '0x2b5')
        self.assertNotIn('sync', proof)

    def test_repeated_sequence(self):
        duplicate = next(r for r in self.rows if r[0] == self.output['packets'][0]['event'])
        self.assertIsNone(replay.select_etw(self.rows + [duplicate], self.output, 13288, 0x2b12ca68a))

    def test_neighbor_allocation(self):
        self.assertIsNone(replay.select_kd(self.trace, self.meta, {**self.proof, 'allocation':'0x1234'}))

    def test_wrong_irq_thread(self):
        lines = self.trace.splitlines()
        good = replay.select_kd(self.trace, self.meta, self.proof)
        idx = good['irq'] - 1
        lines[idx] = replay.re.sub(r'thread=[\da-f]+', 'thread=1234', lines[idx])
        self.assertIsNone(replay.select_kd('\n'.join(lines), self.meta, self.proof))


if __name__ == '__main__':
    unittest.main()
