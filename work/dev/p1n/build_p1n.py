import struct, hashlib, os
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1n.py - p1n = p1m + умолчание A6x\SleepMode 3 -> 0 (IFPC выкл.).
#  0x2b6e2c `mov w10,#3` -> `mov w10,#0`. w10 - и значение при ошибке чтения (csel lt @0x2b6e38),
#  и замена при >6 (csel hi @0x2b6e40); после 0x2b6e40 w10 мёртв (переопределяется csel @0x2b6e98).
#  E1cu: [H+0x1080]=146bfe73 (ниббл 3) - ключа нет ни в реестре (игнорируется), ни в ACPI A6x ⇒ берётся умолчание.
# Подробно: PATCH.md. Запуск из корня:  python work/dev/p1n/build_p1n.py
IN_SHA1 = '8a4871ab7b23de0ce5f18848e82fbbd286c7ccc2'   # p1m unsigned

CODE = [  # (rva, old_word, new_word, old_text, new_text) в PAGE
    (0x2b6e2c, 0x5280006a, 0x5280000a, 'mov w10, #3', 'mov w10, #0'),
]
CONTEXT = [  # 0x2b6de0..0x2b6e54 как в p1c full.disasm и E1cu-разборе
    (0x2b6de0, 0xa9bd53f3), (0x2b6df8, 0xf940ce93), (0x2b6e0c, 0xf9404280), (0x2b6e18, 0x913382c1),
    (0x2b6e20, 0x91334102), (0x2b6e24, 0xd63f0260), (0x2b6e28, 0xb94013e8), (0x2b6e30, 0xf940ce93),
    (0x2b6e34, 0x7100001f), (0x2b6e38, 0x1a88b149), (0x2b6e3c, 0x7100193f), (0x2b6e40, 0x1a898148),
    (0x2b6e44, 0xf9484289), (0x2b6e48, 0xb90013e8), (0x2b6e50, 0xb3400d09), (0x2b6e54, 0xf9084289),
]

def pe_checksum(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]; ck = pe + 0x58
    d = bytearray(b); d[ck:ck+4] = b'\0\0\0\0'
    if len(d) % 4: d += b'\0' * (4 - len(d) % 4)
    s = 0
    for (w,) in struct.iter_unpack('<I', bytes(d)):
        s += w; s = (s & 0xffffffff) + (s >> 32)
    s = (s & 0xffff) + (s >> 16); s = (s & 0xffff) + (s >> 16)
    return (s + len(b)) & 0xffffffff, ck

def sections(b):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    n = struct.unpack_from('<H', b, pe + 6)[0]; o = struct.unpack_from('<H', b, pe + 20)[0]
    out = []
    for i in range(n):
        s = pe + 24 + o + 40 * i
        name = b[s:s+8].rstrip(b'\0').decode()
        vsz, va, rsz, rp = struct.unpack_from('<IIII', b, s + 8)
        out.append((name, s, vsz, va, rsz, rp))
    return out

def foff(b, rva):
    for name, hdr, vsz, va, rsz, rp in sections(b):
        if va <= rva < va + min(vsz, rsz):
            return name, rp + rva - va
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)) if i else '??'

def reloc_hits(b):
    secs = {s[0]: s for s in sections(b)}
    r = secs['.reloc']; end = r[5] + r[2]; p = r[5]; hits = []
    while p < end:
        va, sz = struct.unpack_from('<II', b, p)
        if sz == 0: break
        for k in range((sz - 8) // 2):
            e = struct.unpack_from('<H', b, p + 8 + 2 * k)[0]
            if e >> 12: hits.append((e >> 12, va + (e & 0xfff)))
        p += sz
    return hits

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1m', 'qcdxkm8250-s4a-p1m.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1n.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1m stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)

touched = set(r for r, *_ in CODE)
for t, a in reloc_hits(g):
    for r in touched:
        assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
print('reloc: no entries near patched word')

for rva, w in CONTEXT:
    name, off = foff(g, rva)
    cur = struct.unpack_from('<I', g, off)[0]
    assert name == 'PAGE' and cur == w, 'context mismatch at %x: %08x' % (rva, cur)
print('context: %d words OK' % len(CONTEXT))

for rva, oldw, neww, ot, nt in CODE:
    name, off = foff(g, rva)
    assert name == 'PAGE', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))

c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1n sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
diff = [i for i in range(len(h)) if h[i] != g[i]]
print('diff vs p1m (byte file offsets):', [hex(i) for i in diff])
