import json
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from phase import PhaseWire, Wire, decode_dump, decode_pointer, dump_command, pointer_command, read_phase

RUNS = Path(__file__).resolve().parents[3] / 'runs'


def tokens(value):
    h = f'{value:016x}'
    return h[:8] + '`' + h[8:]


def probe(stop='stop1'):
    return {'Status':{'EffectiveState':'break', 'Raw':{'BreakSinceUtc':stop}}, 'Pending':False}


def archive(case):
    run = RUNS / case
    ptr_reply = json.loads((run/'l0-pointer.json').read_text(encoding='utf-8-sig'))
    base = json.loads((run/'runtime.json').read_text(encoding='utf-8-sig'))['module_base']
    ptr_row = ptr_reply['Output'].strip().splitlines()[-1]
    ptr = decode_pointer(ptr_row, base)
    data = (run/f'{case}-l0.bin').read_bytes()
    lines = []
    for offset in range(0, len(data), 16):
        words = struct.unpack_from('<4I', data, offset)
        lines.append(tokens(ptr+offset)+'  '+' '.join(f'{w:08x}' for w in words))
    return base, ptr, ptr_row, lines


class PhaseTests(unittest.TestCase):
    def test_archived_rings(self):
        for case, expected, count, slots in (('hfi1r5','TIMEOUT_RECORDED',32,[28]),
                                              ('hfi1r6','NO_TIMEOUT',10,[])):
            with self.subTest(case=case):
                base, ptr, row, lines = archive(case)
                current = probe()
                adapter = SimpleNamespace(now=lambda:10, pins=SimpleNamespace(module_base=base), _write=Mock())
                replies = [SimpleNamespace(output=row, probe=current, cursor='p'),
                           SimpleNamespace(output='\n'.join(lines), probe=current, cursor='d')]
                wire = SimpleNamespace(adapter=adapter, command=Mock(side_effect=replies), probe=current)
                summary = read_phase(wire, base)
                actual = json.loads((RUNS/case/'l0-analysis.json').read_text())
                self.assertEqual((expected, count, slots), (summary['status'],summary['record_count'],summary['matched_slots']))
                self.assertEqual(summary['records'], actual['records'])
                self.assertEqual(summary['sha256'], actual['sha256'])
                self.assertEqual([c.args[0] for c in wire.command.call_args_list],
                                 [pointer_command(base), dump_command(ptr)])
                self.assertEqual(adapter._write.call_args.args[1], summary)

    def test_incomplete_unreadable_and_noncontiguous_data(self):
        _, ptr, _, lines = archive('hfi1r5')
        for bad in (lines[:-1], lines[1:], [lines[1],lines[0],*lines[2:]], [*lines,lines[-1]],
                    [lines[0][:-8]+'????????',*lines[1:]]):
            with self.assertRaises(ValueError):
                decode_dump('\n'.join(bad), ptr)

    def test_reject_wrong_cell_and_invalid_pointer(self):
        base, ptr, _, _ = archive('hfi1r6')
        for text in (tokens(base)+' '+tokens(ptr), tokens(base+0x1c6b80)+' '+tokens(0),
                     tokens(base+0x1c6b80)+' '+tokens(2**64-8), '????????'):
            with self.assertRaises(ValueError):
                decode_pointer(text, base)

    def test_changed_stop_aborts(self):
        base, _, row, _ = archive('hfi1r6')
        wire = Mock(probe=probe())
        wire.adapter.now.return_value = 0
        wire.adapter.pins.module_base = base
        wire.command.return_value = SimpleNamespace(output=row, probe=probe('other'))
        with self.assertRaises(ValueError):
            read_phase(wire, base)
        wire.command.assert_called_once()
        wire.adapter._write.assert_not_called()

    def test_wire_permits_only_one_current_dump(self):
        base, ptr, row, _ = archive('hfi1r5')
        w = object.__new__(PhaseWire)
        w.adapter = SimpleNamespace(pins=SimpleNamespace(module_base=base))
        w.probe, w.cursor = probe(), 'p'
        cmd = dump_command(ptr)
        self.assertFalse(w.allow_read(cmd))
        self.assertTrue(w.allow_read(pointer_command(base)))
        with patch.object(Wire, 'command', return_value=SimpleNamespace(output=row, cursor='p',probe=w.probe)):
            w.command(pointer_command(base),5)
            self.assertTrue(w.allow_read(cmd))
            self.assertFalse(w.allow_read(cmd+';g'))
            self.assertFalse(w.allow_read(dump_command(ptr+8)))
            w.cursor = 'foreign'
            self.assertFalse(w.allow_read(cmd))
            w.cursor = 'p'
            w.command(cmd,5)
            self.assertFalse(w.allow_read(cmd))
