"""RO helper: sha256 + internal content dates. Read-only, no writes outside this dir."""
import hashlib, struct, datetime, re
from pathlib import Path

HIVE = Path('C:/elish-pc/work/runs/hive-20261108-afterboot')
OUT2 = Path('C:/elish-pc/work/runs/boot2-20261108/out2')

FILES = [
    ('System.evtx', HIVE / 'System.evtx'),
    ('System2.evtx', OUT2 / 'System2.evtx'),
    ('SYSTEM.after', HIVE / 'SYSTEM.after'),
    ('SYSTEM.v2', HIVE / 'SYSTEM.v2'),
    ('SYSTEM.boot2', OUT2 / 'SYSTEM.boot2'),
    ('KernelBoot.evtx', OUT2 / 'Microsoft-Windows-Kernel-Boot%4Operational.evtx'),
    ('ntbtlog.txt', OUT2 / 'ntbtlog.txt'),
]


def ft(v):
    if v <= 0 or v > 0x2FFFFFFFFFFFFFF:
        return None
    try:
        return datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=v // 10)
    except Exception:
        return None


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def evtx_range(p):
    """Scan 8-byte aligned record headers (0x2a2a) and take min/max FILETIME."""
    data = p.read_bytes()
    lo = hi = None
    n = 0
    i = 4096
    end = len(data) - 24
    while i < end:
        if data[i:i + 4] == b'\x2a\x2a\x00\x00':
            size = struct.unpack_from('<I', data, i + 4)[0]
            if 0x20 <= size <= 0x20000:
                t = ft(struct.unpack_from('<Q', data, i + 0x18)[0])
                if t and datetime.datetime(2015, 1, 1) < t < datetime.datetime(2035, 1, 1):
                    n += 1
                    lo = t if lo is None or t < lo else lo
                    hi = t if hi is None or t > hi else hi
                    i += 8
                    continue
        i += 8
    return n, lo, hi


def regf_ts(p):
    with p.open('rb') as f:
        head = f.read(0x100)
    if head[:4] != b'regf':
        return None
    return ft(struct.unpack_from('<Q', head, 0x14)[0])


print('== SHA256 / size / mtime ==')
for name, p in FILES:
    if not p.exists():
        print(name, 'MISSING', p)
        continue
    m = datetime.datetime.fromtimestamp(p.stat().st_mtime).isoformat()
    print(f'{name:16s} size={p.stat().st_size:9d} mtime={m} sha256={sha(p)}')

print('\n== regf base-block last-write (content) ==')
for name in ('SYSTEM.after', 'SYSTEM.v2', 'SYSTEM.boot2'):
    p = dict(FILES)[name]
    print(name, regf_ts(p))

print('\n== evtx record timestamp range (content) ==')
for name in ('System.evtx', 'System2.evtx', 'KernelBoot.evtx'):
    p = dict(FILES)[name]
    n, lo, hi = evtx_range(p)
    print(f'{name:16s} records={n} first={lo} last={hi}')

print('\n== ntbtlog.txt head/tail ==')
p = dict(FILES)['ntbtlog.txt']
txt = p.read_bytes().decode('cp1251', errors='replace')
lines = [l.rstrip() for l in txt.splitlines() if l.strip()]
print('lines:', len(lines))
for l in lines[:4]:
    print('HEAD:', l[:160])
for l in lines[-4:]:
    print('TAIL:', l[:160])
ts = re.findall(r'\b(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})', txt)
print('iso-like timestamps found:', len(ts), 'min/max:', (min(ts), max(ts)) if ts else None)
starts = [l for l in lines if 'Boot Log' in l or 'начало' in l.lower() or 'Started' in l]
print('boot-log markers:', len(starts))
for l in starts[:6]:
    print('MARK:', l[:160])
for l in starts[-3:]:
    print('MARK-END:', l[:160])
