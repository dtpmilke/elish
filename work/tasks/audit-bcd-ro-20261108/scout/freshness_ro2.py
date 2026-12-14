"""RO helper v2: correct EVTX chunk/record walk, regf last-write at 0x0C, UTF-16 ntbtlog."""
import struct, datetime, re
from pathlib import Path

HIVE = Path('C:/elish-pc/work/runs/hive-20261108-afterboot')
OUT2 = Path('C:/elish-pc/work/runs/boot2-20261108/out2')


def ft(v):
    if v <= 0 or v > 0x2FFFFFFFFFFFFFF:
        return None
    try:
        return datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=v // 10)
    except Exception:
        return None


def evtx_dates(p):
    data = p.read_bytes()
    lo = hi = None
    n = 0
    bad = 0
    for co in range(4096, len(data) - 512, 65536):
        if data[co:co + 8] != b'ElfChnk\x00':
            bad += 1
            continue
        free = struct.unpack_from('<I', data, co + 0x30)[0]
        pos = co + 0x200
        stop = min(co + 0x10000, co + free) if 0x200 <= free <= 0x10000 else co + 0x10000
        while pos + 0x18 <= stop:
            if data[pos:pos + 4] != b'\x2a\x2a\x00\x00':
                break
            size = struct.unpack_from('<I', data, pos + 4)[0]
            if size < 0x18 or pos + size > co + 0x10000:
                break
            t = ft(struct.unpack_from('<Q', data, pos + 0x10)[0])
            if t and datetime.datetime(2015, 1, 1) < t < datetime.datetime(2035, 1, 1):
                n += 1
                lo = t if lo is None or t < lo else lo
                hi = t if hi is None or t > hi else hi
            pos += (size + 7) & ~7
    return n, lo, hi, bad


def regf_ts(p):
    with p.open('rb') as f:
        head = f.read(0x200)
    if head[:4] != b'regf':
        return 'not-regf'
    return (ft(struct.unpack_from('<Q', head, 0x0C)[0]),
            'ver=%d.%d type=%d fmt=%d' % (struct.unpack_from('<I', head, 0x14)[0],
                                          struct.unpack_from('<I', head, 0x18)[0],
                                          struct.unpack_from('<I', head, 0x1C)[0],
                                          struct.unpack_from('<I', head, 0x20)[0]))


print('== regf base-block last-written (content timestamp) ==')
for name, p in [('SYSTEM.after', HIVE / 'SYSTEM.after'), ('SYSTEM.v2', HIVE / 'SYSTEM.v2'),
                ('SYSTEM.boot2', OUT2 / 'SYSTEM.boot2')]:
    print(name, regf_ts(p))

print('\n== evtx record timestamps (UTC) ==')
for name, p in [('System.evtx', HIVE / 'System.evtx'), ('System2.evtx', OUT2 / 'System2.evtx'),
                ('KernelBoot.evtx', OUT2 / 'Microsoft-Windows-Kernel-Boot%4Operational.evtx')]:
    n, lo, hi, bad = evtx_dates(p)
    print(f'{name:16s} records={n} first={lo} last={hi} bad_chunks={bad}')

print('\n== ntbtlog.txt (UTF-16LE) ==')
p = OUT2 / 'ntbtlog.txt'
raw = p.read_bytes()
for enc in ('utf-16', 'cp1251'):
    try:
        txt = raw.decode(enc)
        break
    except Exception:
        continue
lines = [l.strip() for l in txt.splitlines() if l.strip()]
print('encoding_used=', enc, 'lines=', len(lines))
print('FIRST:', lines[0][:200])
print('SECOND:', lines[1][:200] if len(lines) > 1 else '')
print('LAST:', lines[-1][:200])
stamps = [l for l in lines if re.search(r'\d{4}\s+\d{1,2}:\d{2}:\d{2}', l)]
print('timestamped lines:', len(stamps))
for l in stamps[:3]:
    print('TS-HEAD:', l[:200])
for l in stamps[-3:]:
    print('TS-TAIL:', l[:200])
dates = re.findall(r'(\d{4}-\d{2}-\d{2})', txt)
print('iso dates distinct:', sorted(set(dates)))
