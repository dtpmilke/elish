import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import generate as g


class ProposalTests(unittest.TestCase):
    def plan(self, **kwargs):
        return g.generate(0xfffff8016a000000, 123, 'local-review', **kwargs)

    def test_actual_pe(self):
        checked = g.verify_pe(g.DEFAULT_PE)
        self.assertEqual(checked['timeout_dword'], '0x90fff468')
        self.assertEqual(checked['entry_section'], '.text')
        self.assertEqual(checked['timeout_section'], 'PAGE')

    def test_changed_pe_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'changed.sys'
            data = bytearray(g.DEFAULT_PE.read_bytes())
            data[-1] ^= 1
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                self.plan(binary=path)

    def test_semantic_pe_checks_independent_of_hash(self):
        import struct
        import hashlib
        original = g.DEFAULT_PE.read_bytes()
        pe = struct.unpack_from('<I', original, 0x3c)[0]
        opt = pe+24
        count = struct.unpack_from('<H', original, pe+6)[0]
        opt_size = struct.unpack_from('<H', original, pe+20)[0]
        def raw(rva):
            for i in range(count):
                off = opt+opt_size+i*40
                vsize, start, rsize, begin = struct.unpack_from('<4I', original, off+8)
                if start <= rva < start+min(vsize, rsize):
                    return begin+rva-start
            raise AssertionError('missing RVA')
        for offset in (opt+16, raw(0x2bec5c), raw(0x1bbf90+8)):
            with self.subTest(offset=offset), tempfile.TemporaryDirectory() as directory:
                data = bytearray(original)
                data[offset] ^= 1
                path = Path(directory)/'semantic.sys'
                path.write_bytes(data)
                # Bypass only outer SHA check to exercise independent PE gates.
                with patch.object(g, 'SHA256', hashlib.sha256(data).hexdigest()):
                    with self.assertRaises(ValueError):
                        g.verify_pe(path)

    def test_bounds_and_order(self):
        plan = g.generate(0xfffff8016a000000, 1, 'x'*40, include_gx_packet=True)
        self.assertEqual([c['name'] for c in plan['commands']],
                         ['bind-source', 'H', 'waiter', 'saved-caller', 'GXpacket',
                          'hfi-q118', 'hfi-q120obj', 'hfi-qdata', 'gmu-log', 'end-proof'])
        self.assertEqual([c['expected_blob_bytes'] for c in plan['commands'] if c['expected_blob_bytes']],
                         [0x1c00, 0x38, 0x10, 0x90, 0x100, 0x3000, 0x4000])
        for command in plan['commands']:
            self.assertLessEqual(len(command['command'].encode())+128, 3900)
            self.assertEqual(command['command_bytes'], len(command['command'].encode()))

    def test_no_live_actions_and_first_timeout_unfiltered(self):
        plan = self.plan()
        text = '\n'.join(c['command'] for c in plan['commands'])
        for forbidden in ('.call', 'ba17', ' bp ', '; g', '.reboot', 'poi(@x19+0x28)', '@$t18'):
            self.assertNotIn(forbidden, text)
        self.assertIsNone(plan['hardware_install']['executable_command'])
        self.assertEqual(plan['hardware_install']['selected_size'], 4)
        self.assertFalse(plan['hardware_install']['ba_parser_validated'])
        self.assertFalse(plan['hardware_install']['hardware_arming_validated'])
        self.assertEqual(plan['unavailable_components']['L0']['status'], 'UNAVAILABLE_ALLOCATION_LIFETIME_NOT_PROVEN')
        self.assertNotIn('L?0x2800', text)
        self.assertEqual(plan['status'], 'LOCAL_ONLY_NOT_READY')
        self.assertNotIn('GXpacket', [c['name'] for c in plan['commands']])
        self.assertNotIn('dwo(@x19+0x24) ==', text)
        self.assertNotIn('poi(@sp+0x8) == 0xfffff8016a000000+0x2bdc9c', text)

    def test_each_capture_rebinds_source_and_guards_parents(self):
        for item in self.plan()['commands'][1:]:
            text = item['command']
            for condition in ('@pc == 0xfffff8016a000000+0x2bec5c', 'dwo(@pc) == 0x90fff468',
                              '@w23 == 0x102', '@x21 == @$t10', '@x20 == @$t11',
                              '@x19 == @$t12', '@sp == @$t13', 'poi(@sp+0x8) == @$t14'):
                self.assertIn(condition, text)
            self.assertLess(text.index('$vvalid(@x21,0x1c00)'), text.index('poi(@x21+0x1580)'))
            self.assertLess(text.index('$vvalid(@sp,0x10)'), text.index('poi(@sp+0x8)'))
            self.assertLess(text.index('$vvalid(@x20,0x5b0)'), text.index('poi(@x20+0x120)') if 'poi(@x20+0x120)' in text else len(text))

    def test_ownership_and_optional_packet(self):
        items = {c['name']: c['command'] for c in self.plan(include_gx_packet=True)['commands']}
        for name in ('hfi-q118', 'hfi-q120obj', 'hfi-qdata'):
            text = items[name]
            for proof in ('dwo(@x20+0xc0) == 0x30b8', 'poi(@x20+0xe0) != 0',
                          'poi(@x21+0x228) == 0xfffff8016a000000+0x26a170',
                          'poi(@x21+0x230) == 0xfffff8016a000000+0x26a220',
                          'dwo(@x20+0x128) == 0x3', '0x1bbf90', '0x1bc010',
                          'dwo(poi(@x20+0x120)+0x40+0x8) == 0x400'):
                self.assertIn(proof, text)
            self.assertLess(text.index('$vvalid(poi(@x20+0x120),0x70)'), text.index('dwo(poi(@x20+0x120)+0x0)'))
        self.assertIn('.bin @x20+0x120 L?0x100', items['hfi-q120obj'])
        self.assertIn('poi(@sp+0x8) == 0xfffff8016a000000+0x2bdc9c', items['GXpacket'])
        self.assertIn('@x19 == @sp+0x90', items['GXpacket'])
        self.assertIn('$vvalid(@sp+0xc8,0x10)', items['GXpacket'])

    def test_invalid_inputs(self):
        for module in (0, 0xfffff8016a000001, -1, True, '0xfffff8016a000000'):
            with self.assertRaises(ValueError):
                g.generate(module, 1, 'x')
        for boot in (0, -1, True, '1', 0x80000000):
            with self.assertRaises(ValueError):
                g.generate(0xfffff8016a000000, boot, 'x')
        for tag in ('../x', 'a b', 'x;g', 'x"', 'x'*41, '', None):
            with self.assertRaises(ValueError):
                g.generate(0xfffff8016a000000, 1, tag)


if __name__ == '__main__':
    unittest.main()
