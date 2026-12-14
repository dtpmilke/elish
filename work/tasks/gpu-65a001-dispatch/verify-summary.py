"""Read-only PE evidence check for the coordinator; no device access."""
import hashlib
import struct
from pathlib import Path
p = Path('C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys')
b = p.read_bytes()
assert hashlib.sha1(b).hexdigest() == '52ad1a141e7b3409f662d7148b90b241e48d2328'
pe = struct.unpack_from('<I', b, 0x3c)[0]
n = struct.unpack_from('<H', b, pe + 6)[0]
opt_size = struct.unpack_from('<H', b, pe + 20)[0]
base = struct.unpack_from('<Q', b, pe + 48)[0]
sections = []
for i in range(n):
    pos = pe + 24 + opt_size + 40*i
    vs, va, rs, raw = struct.unpack_from('<IIII', b, pos+8)
    sections.append((va, rs, raw))
def read(rva, fmt):
    size = struct.calcsize(fmt)
    for va, rs, raw in sections:
        if va <= rva and rva + size <= va + rs:
            return struct.unpack_from(fmt, b, raw + rva-va)
    raise ValueError(hex(rva))
rows = {}
for name, descriptor in [('A',0x1bbe88),('B',0x1bbe98)]:
    count, ptr = read(descriptor, '<I4xQ')
    assert count == 25
    rows[name] = []
    print(name, 'descriptor',hex(descriptor),'bytes',hex(count*32))
    for i in range(count):
        row = read(ptr-base+i*32, '<IIQIIQ')
        rows[name].append(row)
        key, cnt, p1, cover, pad, p2 = row
        if key not in (13,14):
            continue
        elements = [read(p1-base+j*24, '<6I') for j in range(cnt)]
        ranges=[]
        for j in range(64):
            pair=read(p2-base+j*8,'<II')
            if pair == (65535,65535):
                break
            ranges.append(pair)
        else:
            raise ValueError('no range terminator')
        assert sum(hi-lo+1 for lo,hi in ranges)==cover
        print('key',key,'count',cnt,'cover',cover,'inclusive ranges',ranges)
        for e in elements:
            print(' element', [hex(v) for v in e])
diff=[a[0] for a,c in zip(rows['A'],rows['B']) if a != c]
assert diff==[13,14]
print('differing keys',diff)
for r in (0x1fa48,0x1fa4c,0x2bb0b0,0x2bb0b4,0x2bb0b8):
    print('literal',hex(r),hex(read(r,'<I')[0]))
print('PASS: byte/format evidence; compatibility and runtime not verified')
