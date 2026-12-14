import unittest
from dataclasses import replace

from history import DEFAULT_XML, correlate, read


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = list(read(DEFAULT_XML))

    def report(self, events):
        return correlate(events, 5696, 0x176f41f1520, 5)

    def test_real_retirement(self):
        report = self.report(self.events)
        self.assertEqual(report['status'], 'history_retired')
        self.assertEqual([report[key]['row'] for key in ('history_start','packet','propagated','queue_stop','retired')],
                         [5086,5088,5091,5092,5096])
        self.assertEqual(report['retired']['pid'], 10052)
        self.assertEqual(report['next_token_use']['row'], 5608)
        self.assertEqual(report['first_subsequent_plane']['row'], 7012)
        self.assertFalse(report['dwm_provider_in_consumer'])

    def test_do_not_substitute_retire_from_next_lifetime(self):
        rows = [e for e in self.events if e.row != 5096]
        self.assertEqual(self.report(rows)['status'], 'retirement_unresolved')

    def test_wrong_token_data_or_model(self):
        for field in ('TokenData','Model'):
            rows = [replace(e, data={**e.data,field:'99999'}) if e.row == 5096 else e for e in self.events]
            self.assertEqual(self.report(rows)['status'], 'retirement_unresolved')

    def test_other_process_or_swapchain(self):
        for pid, swap in ((6500, 0x176f41f1520), (5696, 0x1a673c626a0)):
            self.assertEqual(correlate(self.events, pid, swap, 5)['status'], 'missing_or_ambiguous_present_packet')


if __name__ == '__main__':
    unittest.main()
