"""Validate the decoder against unmodified archives and synthetic r9 records."""
from pathlib import Path
import unittest

from firmware_journal import decode, RECORD, R9_TAGS

RUNS = Path(__file__).resolve().parents[1]


class JournalTest(unittest.TestCase):
    def test_stock_r8(self):
        file = RUNS/'hfi1r8/capture/hfi1-gmu-log.bin'
        decoded = decode(file.read_bytes(), profile='stock')
        rx = [r for r in decoded['records'] if r['kind'] == 'rx']
        self.assertEqual(len(rx), 65)
        self.assertIn((37, 0x1010041e), [(r['slot'],r['header']) for r in rx])
        self.assertFalse(any(r['header']==0x1020041e for r in rx))
        self.assertEqual(decoded['available_measurements'], ['rx'])

    def test_fwt4b_irq_and_adjacent_rx(self):
        file = RUNS/'fwt4b-post-20261118-gmu-log.bin'
        decoded = decode(file.read_bytes(), profile='fwt4b')
        rows = decoded['records']
        self.assertEqual(decoded['sha256'],'4bc647fe93417231dae073cf29babeecc6d9e2bdd9d570f6825cbd96759cdb94')
        irqs = [r for r in rows if r['kind']=='irq']
        self.assertEqual(len(irqs),59)
        self.assertTrue(all(r['info']==1 and rows[(r['slot']+1)%1024]['kind']=='rx' for r in irqs))

    def test_proposed_r9_fields_only_on_matching_tags(self):
        data = bytearray(0x4000)
        values = (3, 368 << 16 | 364, 4, 368, 0x1020041e, 368, 0xfe01016c, 0xabcd016d, 0x98760170, 0x8012fedc)
        for i,(tag,value) in enumerate(zip(R9_TAGS,values)):
            RECORD.pack_into(data,16*i,0x21,(0xfffffffa+i)&0xffffffff,tag,value)
        RECORD.pack_into(data,160,0x22,0xffffffff,0x52390001,1)
        RECORD.pack_into(data,176,0x21,0,0x5239000b,1)
        rows = decode(data, profile='r9')['records']
        self.assertEqual([r['kind'] for r in rows[:12]], [*R9_TAGS.values(),'other','other'])
        self.assertEqual((rows[0]['info'],rows[1]['rd'],rows[1]['wr'],rows[2]['length_dwords'],
                          rows[3]['new_read'],rows[4]['sequence'],rows[5]['new_read']),
                         (3,364,368,4,368,0x102,368))
        self.assertEqual((rows[6]['rd'], rows[7]['rd'], rows[8]['wr']),
                         (0xfe01016c, 0xabcd016d, 0x98760170))
        self.assertEqual(rows[9]['prologue_ao'],0x8012fedc)
        self.assertTrue(all(r['kind']=='other' for r in decode(data,profile='stock')['records']))

    def test_full_indices_preserve_physical_slots_across_ring_boundary(self):
        blob = bytearray(0x4000)
        for first_tag, kind in ((0x52390007,'first_rd'), (0x52390008,'repeat_rd')):
            RECORD.pack_into(blob,1023*16,0x21,0xffffffff,first_tag,0xdead016c)
            RECORD.pack_into(blob,0,0x21,0,0x52390009,0xcafe0170)
            RECORD.pack_into(blob,16,0x21,1,0x52390002,0x0170016c)
            rows = decode(blob,profile='r9')['records']
            self.assertEqual([rows[i]['kind'] for i in (1023,0,1)], [kind,'full_wr','indices'])
            self.assertEqual((rows[1023]['rd'],rows[0]['wr']), (0xdead016c,0xcafe0170))
            self.assertEqual((rows[1]['rd'],rows[1]['wr']), (364,368))

    def test_rejects_partial_ring(self):
        with self.assertRaises(ValueError):
            decode(bytes(0x3ff0), profile='r9')

