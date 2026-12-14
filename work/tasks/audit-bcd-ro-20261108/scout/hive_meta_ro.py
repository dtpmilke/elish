"""RO helper v3: hexdump of regf base block + diff summary between hive copies."""
import struct, datetime, hashlib
from pathlib import Path

HIVE = Path('C:/elish-pc/work/runs/hive-20261108-afterboot')
OUT2 = Path('C:/elish-pc/work/runs/boot2-20261108/out2')


def ft(v):
    if v <= 0:
        return None
    try:
        return datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=v // 10)
    except Exception:
        return None


for name, p in [('SYSTEM.after', HIVE / 'SYSTEM.after'), ('SYSTEM.v2', HIVE / 'SYSTEM.v2'),
                ('SYSTEM.boot2', OUT2 / 'SYSTEM.boot2')]:
    with p.open('rb') as f:
        h = f.read(0x40)
    print(name)
    print('  hex:', h[:0x30].hex())
    print('  sig=%s seq=%d/%d ts_raw=0x%016x ts=%s major=%d minor=%d type=%d fmt=%d' % (
        h[:4].decode('latin1'), struct.unpack_from('<I', h, 4)[0], struct.unpack_from('<I', h, 8)[0],
        struct.unpack_from('<Q', h, 0x0C)[0], ft(struct.unpack_from('<Q', h, 0x0C)[0]),
        struct.unpack_from('<I', h, 0x14)[0], struct.unpack_from('<I', h, 0x18)[0],
        struct.unpack_from('<I', h, 0x1C)[0], struct.unpack_from('<I', h, 0x20)[0]))


def diff(a, b, limit=8):
    da, db = a.read_bytes(), b.read_bytes()
    print(f'\ndiff {a.name} vs {b.name}: sizes {len(da)}/{len(db)}')
    if len(da) != len(db):
        return
    offs = [i for i in range(0, len(da), 1) if da[i] != db[i]]
    print('  differing bytes:', len(offs), 'first offsets:', offs[:limit], 'last:', offs[-limit:] if offs else [])
    if offs:
        lo, hi = offs[0], offs[-1]
        print(f'  range {lo:#x}..{hi:#x}')
        for o in offs[:3]:
            print(f'   {o:#x}: {da[o-4:o+8].hex()} -> {db[o-4:o+8].hex()}')


diff(HIVE / 'SYSTEM.after', HIVE / 'SYSTEM.v2')
diff(HIVE / 'SYSTEM.v2', OUT2 / 'SYSTEM.boot2')
