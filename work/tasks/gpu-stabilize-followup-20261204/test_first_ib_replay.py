import struct
import unittest

from bind_first_ib_qdi import bind_capture
from read_preempt_save import MAX_CAPTURE_BYTES, compare_save, packet_at_anchor, replay_anchor


class FirstIBReplayTest(unittest.TestCase):
    def test_bind_wrapped_qdi_entry_to_first_packet(self):
        ring = bytearray(0x8000)
        start = 0x7FE4
        ctx = 0xFFFFA10000001000
        token = 0x1C0C
        entry = bytearray(0x3C)
        struct.pack_into('<I', entry, 0, 1)
        struct.pack_into('<I', entry, 0xC, token)
        struct.pack_into('<Q', entry, 0x18, ctx)
        struct.pack_into('<IIHH', entry, 0x30, 0xA5A55A5A, 52, 0x35, 0x30)
        for i, byte in enumerate(entry):
            ring[(start + i) % len(ring)] = byte
        snapshot = {
            'started': token, 'completed': token - 1, 'submitted': token + 1,
            'device_cpu_va': '0xffffa10000002000', 'preempt_fence': '0x5',
            'started_packet_markers': {
                'pseudo_id1_gpu_records_before_ib': ['0x80004da000'],
                'first_ib_gpu_va': '0x2900440000', 'first_ib_dwords': 975,
            },
        }
        binding = bind_capture(snapshot, ring, start + len(entry))
        self.assertEqual(binding['context_cpu_va'], hex(ctx))
        self.assertEqual(binding['gpu_save_record'], '0x80004da000')
        with self.assertRaisesRegex(ValueError, 'first-packet ring evidence'):
            bind_capture({**snapshot, 'started_packet_markers': {}}, ring, start + len(entry))

    def test_replay_requires_fresh_valid_matching_save(self):
        base, gpu, count = 0x2900440000, 0x80004DA000, 975
        before, after = bytes(MAX_CAPTURE_BYTES), bytearray(MAX_CAPTURE_BYTES)
        struct.pack_into('<II', after, 0x32C, (gpu + 0xA08) & 0xFFFFFFFF, 9)
        struct.pack_into('<6I', after, 0xA08, 0xFADEBAC1, 1, base & 0xFFFFFFFF, base >> 32, count, 3)
        saved = compare_save(before, after, gpu)
        self.assertEqual(replay_anchor(saved, base, count)['intermediate_gpu_address'], hex(base + 12))
        self.assertTrue(replay_anchor({**saved, 'saved_position_raw': count}, base, count)['at_end_of_ib'])
        for changed, reason in (
            ({'section_bytes_changed': False}, 'Freshness'),
            ({'bank_control_raw': '0x00'}, 'zero-bank'),
            ({'bank_control_raw': '0x10f'}, 'bank control'),
            ({'section_dwords': 12}, 'bank control'),
            ({'saved_position_raw': count + 1}, 'outside'),
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, reason):
                replay_anchor({**saved, **changed}, base, count)

    def test_pm4_header_boundary_and_parity(self):
        words = [0x70268000, 0x42A18601, 0x88, 0x70BF8003, 0, 41, 10]
        commands = struct.pack('<7I', *words)
        self.assertEqual(packet_at_anchor(commands, 7, 2)['register'], '0x2a186')
        self.assertEqual(packet_at_anchor(commands, 7, 3)['opcode'], '0x3f')
        self.assertEqual(packet_at_anchor(commands, 7, 4)['offset_in_packet_dwords'], 1)
        self.assertIsNone(packet_at_anchor(commands, 7, 7))
        words[0] ^= 0x8000
        with self.assertRaisesRegex(ValueError, 'parity'):
            packet_at_anchor(struct.pack('<7I', *words), 7, 0)


if __name__ == '__main__':
    unittest.main()
