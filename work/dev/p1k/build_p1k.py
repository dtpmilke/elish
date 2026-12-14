import struct, hashlib, os
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1k.py - p1k = p1j + «включить INTF index 3 (второй DSI) в major6-наборе MDP6» (3 инструкции в функции cef10):
#   0xCEFA8: stp xzr,xzr,[x9,#0x20]   -> add x10,x6,x6        (x6=0x800 -> x10=0x1000; x10 на этом участке не живой: читается только после def на 0xCF008)
#   0xCEFAC: str xzr,[x9,#0x30]       -> str x10,[x9,#0x18]   (DAT_0x21F2A0[index3] = 0x1000; индексы 4..6 остаются нулевыми из статической инициализации)
#   0xCF114: stp w14,w14,[x0,#0x34]   -> stp w7,w14,[x0,#0x34] (caps+0x34 INTF count 2 -> 3; w7=3 определён на 0xCF0D4; caps+0x38 PP=2 без изменений)
# Основание: docs/GPU-MDP6-ABI-2026-11-03.md («Конкретный пробел dualDSI») + codex DISPLAY-HANDOFF (после E1cf): c9fd0 перебирает INTF 1..count по таблице 0x21F2A0
# и читает тип блока из железа (base+0x6b000+0x25c); для SM8250 INTF 6b000/6b800/6c000/6c800 = DP/DSI/DSI/DP => DSI0=index2 (0x800), DSI1=index3 (0x1000).
# Запуск из work/dev:  python p1k/build_p1k.py   (вход p1j/qcdxkm8250-s4a-p1j.unsigned.sys sha1 f5078024...)
IN_SHA1 = 'f50780246c6ef632c2e532597a4d7d7baca3b62f'
PATCHES = [  # (rva, old_bytes_hex, new_word)
    (0xCEFA8, None, 0x8B0600CA),   # add x10, x6, x6
    (0xCEFAC, None, 0xF9000D2A),   # str x10, [x9, #0x18]
    (0xCF114, None, 0x2906B807),   # stp w7, w14, [x0, #0x34]
]
EXPECT_OLD = {0xCEFA8: 'stp xzr, xzr, [x9, #0x20]', 0xCEFAC: 'str xzr, [x9, #0x30]', 0xCF114: 'stp w14, w14, [x0, #0x34]'}
EXPECT_NEW = {0xCEFA8: 'add x10, x6, x6', 0xCEFAC: 'str x10, [x9, #0x18]', 0xCF114: 'stp w7, w14, [x0, #0x34]'}

def pe_checksum(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]; ck = pe + 0x58
    d = bytearray(b); d[ck:ck+4] = b'\0\0\0\0'
    if len(d) % 4: d += b'\0' * (4 - len(d) % 4)
    s = 0
    for (w,) in struct.iter_unpack('<I', bytes(d)):
        s += w; s = (s & 0xffffffff) + (s >> 32)
    s = (s & 0xffff) + (s >> 16); s = (s & 0xffff) + (s >> 16)
    return (s + len(b)) & 0xffffffff, ck

def rva2off(b, rva):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    n = struct.unpack_from('<H', b, pe + 6)[0]; o = struct.unpack_from('<H', b, pe + 20)[0]
    for i in range(n):
        s = pe + 24 + o + 40 * i
        vsz, va, rsz, rp = struct.unpack_from('<IIII', b, s + 8)
        if va <= rva < va + min(vsz, rsz):
            return rp + rva - va
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return '%s %s' % (i[0].mnemonic, i[0].op_str) if i else '??'

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1j', 'qcdxkm8250-s4a-p1j.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1k.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1j stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)
for rva, _, neww in PATCHES:
    off = rva2off(g, rva)
    oldw = struct.unpack_from('<I', g, off)[0]
    print('RVA 0x%x file 0x%x old %08x = %s' % (rva, off, oldw, dec(oldw, rva)))
    assert dec(oldw, rva) == EXPECT_OLD[rva], 'unexpected original instruction at %x' % rva
    assert dec(neww, rva) == EXPECT_NEW[rva], 'new encoding decodes as %s (want %s)' % (dec(neww, rva), EXPECT_NEW[rva])
    struct.pack_into('<I', h, off, neww)
    print('        new %08x = %s' % (neww, dec(neww, rva)))
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1k sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
print('diff vs p1j offsets:', [hex(i) for i in range(len(h)) if h[i] != g[i]])
