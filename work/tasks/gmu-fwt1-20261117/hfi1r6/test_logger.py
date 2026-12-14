"""Offline logger command, ownership and signed-image checks."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from logger import IMAGE, make_logger, rows

BASE = 0xfffff803db3c0000
OWNER = '21' * 16
LIB = IMAGE.parents[3] / 'tools/kd-v3/kdv3-lib.ps1'


class LoggerTests(unittest.TestCase):
    def setUp(self):
        self.plan = make_logger(BASE, OWNER)
        self.owned = (f'4: kd> 18 e Disable Clear  fffff803`db3d0920     0001 (0001) '
                      f'qcdxkm8250+0x10920 "{self.plan.body}"')

    def test_generated_command_through_real_offline_kd_validator(self):
        command = self.plan.install('4: kd>')
        script = ('. $env:HFI_TEST_LIB; Test-KdCommandLine -Line $env:HFI_TEST_CMD '
                  '-Normalize | ConvertTo-Json -Compress')
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                                 '-Command', script], capture_output=True, timeout=15,
                                env=dict(os.environ, HFI_TEST_LIB=str(LIB), HFI_TEST_CMD=command))
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        receipt = json.loads(result.stdout.decode('utf-8-sig'))
        self.assertTrue(receipt['Ok'], receipt)
        self.assertFalse(receipt['Changed'])
        self.assertEqual(receipt['Command'], command)
        self.assertEqual(receipt['Errors'], [])

    def test_match_stays_stopped(self):
        self.assertEqual(self.plan.body,
            '.if (@w0 == 0x497) { .if (@lr == 0xfffff803db67ec5c) '
            '{ .echo [HFI-LOGGER-STOP:' + OWNER + ']; r pc; r lr; r w0 } '
            '.else { gc } } .else { gc }')

    def test_image_or_input_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / 'wrong.sys'
            wrong.write_bytes(b'other image')
            with self.assertRaises(ValueError):
                make_logger(BASE, OWNER, wrong)
        for base, owner in ((BASE + 1, OWNER), (0x1000, OWNER), (BASE, 'x' * 32)):
            with self.assertRaises(ValueError):
                make_logger(base, owner)

    def test_clear_only_owned_slot(self):
        self.assertEqual(self.plan.clear(self.owned), 'bc 18')
        self.assertIsNone(self.plan.clear('0: kd>'))
        for other in (self.owned.replace(OWNER, 'ab' * 16), self.owned.replace('db3d0920', 'db3d0924'),
                      self.owned.replace(' 0001 (0001)', ' e 4 0001 (0001)'),
                      self.owned.replace('18 e', '18 d'), self.owned + '\n' + self.owned,
                      'transport error'):
            with self.subTest(other=other), self.assertRaises(ValueError):
                self.plan.clear(other)

    def test_refuse_occupied_slot_or_logger(self):
        for occupied in (self.owned, self.owned.replace('18 e', '14 e')):
            with self.assertRaises(ValueError):
                self.plan.install(occupied)

    def test_historical_kd_software_row(self):
        archive = IMAGE.parents[2] / 'runs/fwt2a-kd-full.log'
        for line in archive.read_text(encoding='utf-8', errors='replace').splitlines():
            if ' e Disable Clear  fffff803`6668cd10 ' in line and 'qcdxkm8250+0x1cd10 "' in line:
                break
        else:
            self.fail('archived software breakpoint row missing')
        state, fields = rows(line)[4]
        self.assertEqual(state, 'e')
        self.assertTrue(fields.startswith('fffff803`6668cd10 '))
        # Keep the exact engine spacing, DML labels, pass count and symbol
        # format. Supply the r6 identity fields in place of the historical ID4.
        prefix = line.split('"', 1)[0]
        prefix = prefix.replace('4 e Disable', '18 e Disable')
        prefix = prefix.replace('fffff803`6668cd10', 'fffff803`db3d0920')
        prefix = prefix.replace('+0x1cd10', '+0x10920')
        self.assertTrue(self.plan.check(f'{prefix}"{self.plan.body}"'))
        with self.assertRaises(ValueError):
            self.plan.check(line.replace('4 e Disable', '18 e Disable'))

