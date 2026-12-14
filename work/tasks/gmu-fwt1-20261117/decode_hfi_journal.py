"""Decode recorded FWT4 marker without equating one IRQ with one message."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

MARKER = 0x48464934

def decode(path):
    blob = path.read_bytes()
    if len(blob) != 0x4000:
        raise ValueError('Expected complete 0x4000 GMU journal')
    records = [(o//16, *struct.unpack_from('<4I', blob, o)) for o in range(0, len(blob), 16)
               if any(blob[o:o+16])]
    irq = [r for r in records if r[1] == 0x21 and r[3] == MARKER]
    received = [r for r in records if r[1] == 0x21 and r[3] == 2]
    contiguous = [r[0] for r in records] == list(range(len(records)))
    forward = all(0 < ((b[2]-a[2]) & 0xffffffff) < 0x80000000 for a,b in zip(records, records[1:]))
    ordered = contiguous and len(records) < 1024 and forward
    result = {
        'file': str(path), 'sha256': hashlib.sha256(blob).hexdigest(),
        'records': len(records), 'irq_markers': len(irq),
        'irq_info_bit0_set': sum(bool(r[4] & 1) for r in irq),
        'irq_info_bit0_clear': sum(not bool(r[4] & 1) for r in irq),
        'hfi_received_events': len(received),
        'physical_order_supported': ordered,
        'last_received_seq_in_physical_order': hex(received[-1][4] >> 20) if ordered and received else None,
        'markers': [{'slot': r[0], 'timestamp': hex(r[2]), 'info': hex(r[4])} for r in irq],
        'tail_physical_records': [{'slot': r[0], 'type': hex(r[1]), 'timestamp': hex(r[2]),
                                  'a': hex(r[3]), 'b': hex(r[4])} for r in records[-30:]],
        'limitations': ['IRQ count is not message count; a single IRQ can drain multiple messages.',
                        'Absent marker is inconclusive until normal IRQ marker transport is validated.',
                        'No independent CM3 execution heartbeat is supplied by this marker.',
                        'A full or discontinuous ring is not chronologically reordered without producer metadata.'],
    }
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal', type=Path)
    args = parser.parse_args()
    print(json.dumps(decode(args.journal), indent=2))
