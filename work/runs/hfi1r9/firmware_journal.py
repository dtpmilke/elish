"""Decode host-visible GMU ring bytes offline. Record order is physical slot order."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

RECORD = struct.Struct('<4I')
R9_TAGS = {
    0x52390001: 'irq',
    0x52390002: 'indices',
    0x52390003: 'length',
    0x52390004: 'read_store',
    0x52390005: 'header',
    0x52390006: 'discard',
    0x52390007: 'first_rd',
    0x52390008: 'repeat_rd',
    0x52390009: 'full_wr',
    0x5239000a: 'irq_entry_ao',
}
PROFILES = {
    'stock': ('rx',),
    'fwt4b': ('irq', 'rx'),
    'r9': ('rx', *R9_TAGS.values()),
}


def decode(blob: bytes, *, profile: str) -> dict:
    if profile not in PROFILES:
        raise ValueError('unknown GMU journal profile')
    if len(blob) != 1024 * RECORD.size:
        raise ValueError('expected one complete 0x4000-byte GMU ring')
    records = []
    for slot, (record_type, ticks, a, b) in enumerate(RECORD.iter_unpack(blob)):
        kind = 'other'
        if record_type == 0x21:
            if a == 2:
                kind = 'rx'
            elif profile == 'fwt4b' and a == 0x48464934:
                kind = 'irq'
            elif profile == 'r9':
                kind = R9_TAGS.get(a, 'other')
        row = dict(slot=slot, type=record_type, ticks=ticks, a=a, b=b, kind=kind)
        if kind == 'irq':
            row['info'] = b
        elif kind == 'irq_entry_ao':
            row['prologue_ao'] = b
        elif kind == 'indices':
            row.update(rd=b & 0xffff, wr=b >> 16)
        elif kind in ('first_rd', 'repeat_rd'):
            row['rd'] = b
        elif kind == 'full_wr':
            row['wr'] = b
        elif kind == 'length':
            row['length_dwords'] = b
        elif kind in ('read_store', 'discard'):
            row['new_read'] = b
        elif kind in ('rx', 'header'):
            row.update(header=b, sequence=b >> 20)
        records.append(row)
    return dict(profile=profile, sha256=hashlib.sha256(blob).hexdigest(),
                available_measurements=list(PROFILES[profile]), records=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal', type=Path)
    parser.add_argument('--profile', choices=PROFILES, required=True)
    args = parser.parse_args()
    print(json.dumps(decode(args.journal.read_bytes(), profile=args.profile), indent=2))
