import struct
import unittest
from pathlib import Path
from firmware_layout import parse_blocks, address_to_offset, offset_to_address, require_fwt1_layout, audit


class LayoutTests(unittest.TestCase):
    def test_allocation_does_not_create_loaded_payload(self):
        image = struct.pack('<4I', 0x4000, 0, 1, 0x8000)
        blocks = parse_blocks(image)
        with self.assertRaises(ValueError):
            address_to_offset(blocks, 0x9e00, 24)

    def test_range_cannot_cross_payload_boundary(self):
        image = struct.pack('<4I', 0x4000, 4, 0, 0) + b'1234'
        blocks = parse_blocks(image)
        self.assertEqual(address_to_offset(blocks, 0x4000, 4), 16)
        with self.assertRaises(ValueError):
            address_to_offset(blocks, 0x4002, 4)
        with self.assertRaises(ValueError):
            offset_to_address(blocks, 0)

    def test_malformed_container(self):
        for image in (b'123', struct.pack('<4I', 0, 8, 0, 0) + b'1234',
                      struct.pack('<4I', 0xfffffffe, 4, 0, 0) + b'1234'):
            with self.assertRaises(ValueError):
                parse_blocks(image)

    def test_real_fwt1_regression(self):
        here = Path(__file__).resolve().parent
        original = (here.parents[1] / 'dev/d6-gpu/a650_gmu.bin').read_bytes()
        patched = (here / 'a650_gmu.fwt1.bin').read_bytes()
        blocks = parse_blocks(original)
        self.assertEqual(len(blocks), 16)
        self.assertEqual(address_to_offset(blocks, 0x1c84, 4), 0x1b44)
        self.assertEqual(address_to_offset(blocks, 0x95cc, 4), 0x8fa8)
        self.assertEqual(offset_to_address(blocks, 0x97dc), 0x10004478)
        self.assertEqual(address_to_offset(blocks, 0x10004500, 4), 0x9864)
        with self.assertRaises(ValueError):
            require_fwt1_layout(original)
        result = audit(original, patched)
        self.assertFalse(result['fwt1_layout_valid'])
        self.assertEqual(len(result['changes']), 25)
        self.assertEqual(sum(int(c['loaded_address'], 16) >= 0x10004000
                             for c in result['changes']), 21)


if __name__ == '__main__':
    unittest.main()
