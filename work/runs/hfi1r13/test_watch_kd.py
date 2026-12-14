import contextlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import queue_tail as queue
import watch_kd as kd

R11 = kd.HERE.parent / 'hfi1r11/live'
R9 = kd.HERE.parent / 'hfi1r9/live/coresync'
OLD_LOGGER = 'ElishFrame-390406362ba5401f8596fe4f1c13fe1c'


class ObserverTests(unittest.TestCase):
    def test_archive_search_and_wait_object(self):
        self.assertEqual(kd.worker_addresses((R11 / 'wait-stack.log').read_text()), ['ffffb0022d842500'])
        addr = 'ffff9402f161f080'
        detail = next(R9.glob('thread-' + addr + '*.txt')).read_text()
        self.assertEqual(kd.wait_objects(detail, addr), [])  # wrong thread function
        detail = detail.replace('dxgkrnl!DpiPowerArbiterThread', 'cdd!PresentWorkerThread')
        self.assertEqual(kd.wait_objects(detail, addr), [('ffff9402f1798030', 'NotificationEvent')])
        self.assertEqual(kd.wait_objects(detail, 'ffffb0022d842500'), [])
        self.assertEqual(kd.signal_state(next(R9.glob('dt-nt-_DISPATCHER_HEADER-ffff9402f26dd610*.txt')).read_text()), 0)

    def test_r11_logger_and_saved_buffers(self):
        table = json.loads((R11 / 'fatal-inspect.json').read_text(encoding='utf-8-sig'))[-1]['Output']
        self.assertEqual(kd.logger_id(table, OLD_LOGGER), 0x36)
        with self.assertRaises(ValueError):
            kd.logger_id(table, OLD_LOGGER[:-1])
        receipt = json.loads((R11 / 'postmortem.json').read_text(encoding='utf-8-sig'))[-1]['Output']
        self.assertEqual(kd.saved_buffers(receipt, OLD_LOGGER, 0x36, R11 / 'kd-frame.etl'), 32)
        with self.assertRaises(ValueError):
            kd.saved_buffers(receipt.replace('Saved 32 Buffers', 'Failed'), OLD_LOGGER, 0x36, R11 / 'kd-frame.etl')

    def test_resume_own_stop_only_and_always_preserve_failure(self):
        with tempfile.TemporaryDirectory() as t:
            w = object.__new__(kd.Watch)
            w.pin = (1, 2, 3, 4)
            w.out = Path(t)
            with patch.object(w, 'state', return_value={'State': 'break'}), patch.object(w, 'invoke') as invoke:
                with self.assertRaises(RuntimeError), w.stopped('gap'):
                    self.fail()
                invoke.assert_not_called()
            with patch.object(w, 'stopped', return_value=contextlib.nullcontext()), \
                 patch.object(w, 'state', return_value={'State': 'break'}), \
                 patch.object(w, 'read', side_effect=RuntimeError('fixture read failed')):
                result = w.snapshot({'ffff9402f161f080': '0004.0358'}, OLD_LOGGER)
                self.assertEqual(result['queue'], 'unavailable')
                self.assertEqual(result['tdr_timing'], 'unestablished')
                self.assertTrue(result['errors'])
                self.assertTrue((Path(t) / 'snapshot-progress.json').is_file())

    def test_actual_r11_queue_tail(self):
        data = queue.analyze(R11 / 'kd-frame.xml', 'reason=timeout pid=5696')
        self.assertEqual(data['marker_status'], 'missing_or_ambiguous')
        self.assertEqual(data['events'][175], 9)
        self.assertEqual(data['events'][176], 11)
        self.assertTrue(data['stops_without_start'])

    def test_marker_and_tdr_order(self):
        def event(guid, eid, payload=''):
            return (f'<Event xmlns="{queue.NS[1:-1]}"><System><Provider Guid="{{{guid}}}"/><EventID>{eid}</EventID>'
                    '<Execution ProcessID="27" ThreadID="8"/><TimeCreated SystemTime="2026-11-01T00:00:00Z"/>'
                    f'</System><EventData>{payload}</EventData></Event>')
        def packet(eid):
            fields = {'hContext': '2', 'PacketType': '0', 'SubmitSequence': '8', 'pQueuePacket': '3'}
            fields.update({'bPreempted': 'false', 'bTimeouted': 'false'} if eid == 180
                          else {'bPresent': 'true', 'hDmaBuffer': '1'})
            return event(queue.PROVIDER, eid, ''.join(f'<Data Name="{k}">{v}</Data>' for k, v in fields.items()))
        text = 'reason=timeout frame=8 pid=27'
        m = event(queue.GAP_PROVIDER, 0, '<Binary>' + text.encode('utf-16le').hex() + '</Binary>')
        with tempfile.TemporaryDirectory() as d:
            xml = Path(d) / 'segment.xml'
            def write(*events):
                xml.write_text('<Events>' + ''.join(e.replace('00:00:00Z', f'00:00:00.{i:09d}Z')
                                                    for i, e in enumerate(events)) + '</Events>')
            write(packet(178), m, event(queue.PROVIDER, 540), packet(180))
            flow = queue.analyze(xml, text)
            self.assertEqual(flow['marker_status'], 'matched_payload')
            self.assertEqual(flow['tdr_ordinals_before_marker'], [])
            self.assertEqual(flow['tdr_ordinals_after_marker'], [3])
            self.assertEqual(flow['at_marker']['queue_without_observed_terminal_stop'][0]['sequence'], 8)
            self.assertEqual(flow['queue_without_observed_terminal_stop'], [])
            self.assertEqual(queue.analyze(xml, 'reason=timeout pid=28')['marker_status'], 'missing_or_ambiguous')
            run = 'a' * 32
            resume = event(queue.GAP_PROVIDER, 0, '<Data>kd_resumed run=' + run + '</Data>').replace('ProcessID="27"', 'ProcessID="12"')
            write(event(queue.PROVIDER, 540), m, event(queue.PROVIDER, 541), resume, event(queue.PROVIDER, 547))
            audit = queue.analyze(xml, text, run)
            self.assertEqual(audit['tdr_ordinals_before_marker'], [1])
            self.assertEqual(audit['tdr_between_gap_and_resume_order_unknown_relative_to_stop'], [3])
            self.assertEqual(audit['tdr_observed_after_kd_resumed'], [5])
            self.assertEqual(queue.analyze(xml, text, 'b'*32)['resume_anchor_status'], 'missing_or_ambiguous')
            xml.write_text('<Events>' + m + resume + event(queue.PROVIDER, 540) + '</Events>')
            self.assertEqual(queue.analyze(xml, text, run)['resume_anchor_status'], 'missing_or_ambiguous')
            xml.write_text('<Events>' + m + m + '</Events>')
            self.assertEqual(queue.analyze(xml, text)['marker_status'], 'missing_or_ambiguous')


if __name__ == '__main__':
    unittest.main()
