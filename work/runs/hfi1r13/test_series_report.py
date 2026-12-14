"""Exercise series selection with a series-format envelope around the real r12 ETW call."""
import unittest

import series_report as series


class Series(unittest.TestCase):
    def test_log_formats(self):
        log = ('pid=a tid=b qpc_frequency=c started qpc=10 hr=0x00000000\n'
               'swap=d hwnd=e\nframe=1 expected=10 begin qpc=11 hr=0x00000000\n'
               'frame=1 fence_value=1 fence returned qpc=12 hr=0x00000000\n'
               'frame=1 present begin qpc=13 hr=0x00000000\nframe=1 present returned qpc=14 hr=0x00000000\n'
               'frame=1 accepted=10\nframe=1 statistics_present=10 refresh=20 sync_qpc=30 shown qpc=15 hr=0x00000000')
        pid, tid, swap, frames = series.parse_probe(log)
        self.assertEqual((pid,tid,swap,frames[1]['accepted'],frames[1]['sync_qpc']),(10,11,13,16,48))

    def test_real_etw_with_and_without_probe_statistics(self):
        from replay_frames import RUNS
        live = RUNS/'hfi1r12/live'
        xml = live/'frame.xml'
        records = list(series.rows(xml))
        scheduler = list(series.read_xml(xml))
        call = series.only(series.scopes(records,6572,9260,0x166a61f1ba0))
        cache = {}
        probe = dict(expected=1,accepted=1)
        target = series.identify(1,probe,call,records,scheduler,live/'result',xml,cache)
        self.assertEqual(target['first_gap'],'app_statistics_after_etw_vsync')
        self.assertFalse(target['dxgi_matched'])
        self.assertEqual(target['etw']['present_id'],'0x2b5')
        self.assertEqual(target['queue_stop']['event'],10006)
        shown = series.identify(1, dict(**probe, statistics_present=1,refresh=13288,sync_qpc=0x2b12ca68a),
                                call,records,scheduler,live/'result',xml,cache)
        self.assertIsNone(shown['first_gap'])
        self.assertTrue(shown['dxgi_matched'])
        self.assertEqual(shown['etw']['sync'],10284)


if __name__ == '__main__':
    unittest.main()
