"""Integration regression: driver entry must remain stopped for installation."""
from pathlib import Path
import re
import unittest


class EntryPresetTests(unittest.TestCase):
    def test_dedicated_entry_has_no_automatic_continue_or_old_probes(self):
        lines = [line.strip() for line in Path(__file__).with_name('preset-hfi-entry.kd').read_text().splitlines()
                 if line.strip() and not line.lstrip().startswith('#')]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[:2], ['sxd ld', 'sxd ud'])
        self.assertTrue(lines[2].startswith('bu13 /1 qcdxkm8250+0x1335f0 '))
        self.assertIn('[HFI-ENTRY-STOP]', lines[2])
        self.assertNotRegex(lines[2], r'(?:^|;)\s*g(?:\s|"|$)')
        self.assertNotIn('.call', lines[2]); self.assertNotIn('bc ', '\n'.join(lines))


if __name__ == '__main__': unittest.main()
