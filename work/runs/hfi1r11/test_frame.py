import unittest

from frame import analyze
from replay import replay


def record(i, event, **fields):
    data = {key: [str(value)] for key, value in fields.items()}
    data['_execution'] = (601, 14)
    return i, event, data


def sample():
    dma = dict(hContext=7, ulQueueSubmitSequence=15, PacketType=0)
    out = dict(pDxgAdapter=201, VidPnSourceId=0)
    packed = (15 << 32) + 1
    return [
        record(1, 42, pIDXGISwapChain=6000, Flags=0),
        record(2, 178, hContext=7, SubmitSequence=15, bPresent=True),
        record(3, 175, uliSubmissionId=140, **dma),
        record(4, 43, Result=0),
        record(5, 176, uliCompletionId=140, bPreempted=False, **dma),
        record(6, 259, FlipSubmitSequence=packed, **out),
        record(7, 17, FlipFenceId=packed, **out),
    ]


class FrameChecks(unittest.TestCase):
    def status(self, events):
        return analyze(events)['frame']['status']

    def test_full(self):
        f = analyze(sample(), pid=601)['frame']
        self.assertEqual(f['status'], 'confirmed_in_window')
        self.assertEqual(f['completed_dma'], [dict(fence='0x8c', start=3, stop=5)])
        self.assertEqual(f['dxgi_present']['stop'], 4)
        self.assertIsNone(analyze(sample(), pid=602)['frame'])

    def test_missing_or_foreign(self):
        for key, value, index, expected in [
            ('hContext', '8', 4, 'dma_completion_unobserved'),
            ('uliCompletionId', '141', 4, 'dma_completion_unobserved'),
            ('bPreempted', 'true', 4, 'dma_completion_unobserved'),
            ('VidPnSourceId', '2', 6, 'sync_confirmation_unobserved'),
            ('pDxgAdapter', '202', 6, 'sync_confirmation_unobserved'),
            ('FlipFenceId', str((15 << 32)+2), 6, 'sync_confirmation_unobserved'),
        ]:
            with self.subTest(key=key):
                events = sample()
                events[index][2][key] = [value]
                self.assertEqual(self.status(events), expected)

    def test_collision(self):
        events = [*sample(), record(8, 178, hContext=8, SubmitSequence=15, bPresent=False)]
        f = analyze(events)['frame']
        self.assertEqual(f['status'], 'ambiguous_sequence')
        self.assertEqual(f['sync_events'], [])

    def test_partial(self):
        self.assertEqual(self.status(sample()[:-2]), 'flip_request_unobserved')
        self.assertEqual(self.status(sample()[:-1]), 'sync_confirmation_unobserved')
        self.assertEqual(self.status([*sample(), (8, 178, {})]), 'submit_coverage_incomplete')
        events = sample()
        events[4] = (8, *events[4][1:])
        self.assertEqual(self.status(sorted(events)), 'completion_order_unresolved')

    def test_r10_archive(self):
        result = replay()
        self.assertEqual(result['frame_chain'], 'unobserved')
        self.assertTrue(result['capture_ended_before_fault'])
        self.assertEqual(result['target_event_sets'], 0)


if __name__ == '__main__':
    unittest.main()
