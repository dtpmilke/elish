import struct, hashlib, os
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1m.py - p1m = p1l + две kd-правки пресета preset-e1cq.kd, вшитые в код (без отладчика):
#  SKIP-B3 (bp20 @0x29c604): при w20==3 обнулить [x22+0x630] перед чтением (узел/блок 3, VIDC).
#  QCR (bu3, после QueryChildRelations): child0 тип 3 -> тип 1, +4 = 5; +8 (strh w1+0x7c) как в оригинале.
# Code cave: хвост секции PAGE за VirtualSize (RVA 0x355714..0x355800 в файле нули), VirtualSize PAGE 0xf7714 -> 0xf7800.
# Подробно: PATCH.md. Запуск из корня:  python work/dev/p1m/build_p1m.py
IN_SHA1 = '2be0ee242c9a8bd6da7640ce17f7e28603efddbb'
PAGE_VSZ_OLD, PAGE_VSZ_NEW = 0xf7714, 0xf7800

def B(pc, t):    return 0x14000000 | (((t - pc) >> 2) & 0x3ffffff)
def CBNZW(pc, t, rt): return 0x35000000 | ((((t - pc) >> 2) & 0x7ffff) << 5) | rt

CAVE_P1, CAVE_Q1, CAVE_Q2 = 0x355720, 0x355740, 0x355760
CAVE = []  # (rva, word, expected_text)
def emit(rva, w, txt): CAVE.append((rva, w, txt))
# P1: SKIP-B3
a = CAVE_P1
emit(a + 0x00, 0x51000e89, 'sub w9, w20, #3')
emit(a + 0x04, CBNZW(a + 0x04, a + 0x0c, 9), 'cbnz w9, #0x%x' % (a + 0x0c))
emit(a + 0x08, 0xb90632df, 'str wzr, [x22, #0x630]')
emit(a + 0x0c, 0xb94632c9, 'ldr w9, [x22, #0x630]')            # исходная инструкция 0x29c604
emit(a + 0x10, B(a + 0x10, 0x29c608), 'b #0x29c608')
# Q1: вместо 0x295030 str w8,[x20] (w8=3)
a = CAVE_Q1
emit(a + 0x00, CBNZW(a, a + 0x14, 23), 'cbnz w23, #0x%x' % (a + 0x14))
emit(a + 0x04, 0x52800030, 'mov w16, #1')
emit(a + 0x08, 0x528000b1, 'mov w17, #5')
emit(a + 0x0c, 0x29004690, 'stp w16, w17, [x20]')
emit(a + 0x10, B(a + 0x10, 0x295034), 'b #0x295034')
emit(a + 0x14, 0xb9000288, 'str w8, [x20]')                     # исходная инструкция 0x295030
emit(a + 0x18, B(a + 0x18, 0x295034), 'b #0x295034')
# Q2: вместо 0x295058 str w25,[x20,#4]
a = CAVE_Q2
emit(a + 0x00, CBNZW(a, a + 0x08, 23), 'cbnz w23, #0x%x' % (a + 0x08))
emit(a + 0x04, B(a + 0x04, 0x29505c), 'b #0x29505c')
emit(a + 0x08, 0xb9000699, 'str w25, [x20, #4]')                # исходная инструкция 0x295058
emit(a + 0x0c, B(a + 0x0c, 0x29505c), 'b #0x29505c')

CODE = [  # (rva, old_word, new_word, old_text, new_text) в PAGE
    (0x29c604, 0xb94632c9, B(0x29c604, CAVE_P1), 'ldr w9, [x22, #0x630]', 'b #0x%x' % CAVE_P1),
    (0x295030, 0xb9000288, B(0x295030, CAVE_Q1), 'str w8, [x20]', 'b #0x%x' % CAVE_Q1),
    (0x295058, 0xb9000699, B(0x295058, CAVE_Q2), 'str w25, [x20, #4]', 'b #0x%x' % CAVE_Q2),
]
CONTEXT = [  # соседние инструкции, которые обязаны быть как ожидается (контекст анализа живости)
    (0x29c600, 0x9b095516), (0x29c608, 0x34000329), (0x29c66c, 0x11000694), (0x29c670, 0x7100229f),
    (0x295028, 0x52800068), (0x29502c, 0xb90013ff), (0x295034, 0xf95dd2a0), (0x295040, 0x9400b388),
    (0x295054, 0x1101f028), (0x29505c, 0x79001288), (0x295060, 0x2902da9f),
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

def foff(b, rva, raw=False):
    # raw=True: в пределах SizeOfRawData (для хвоста PAGE за VirtualSize)
    for name, hdr, vsz, va, rsz, rp in sections(b):
        lim = rsz if raw else min(vsz, rsz)
        if va <= rva < va + lim:
            return name, rp + rva - va
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)) if i else '??'

def reloc_pages(b):
    name, off = foff(b, 0x35a000)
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
src = os.path.join(here, '..', 'p1l', 'qcdxkm8250-s4a-p1l.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1m.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1l stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)

# гейт: секция PAGE, её хвост
page = [s for s in sections(g) if s[0] == 'PAGE'][0]
_, phdr, pvsz, pva, prsz, prp = page
assert pvsz == PAGE_VSZ_OLD and prsz >= PAGE_VSZ_NEW, (hex(pvsz), hex(prsz))
nxt = min(s[3] for s in sections(g) if s[3] > pva)
assert pva + PAGE_VSZ_NEW <= nxt
tail = g[prp + PAGE_VSZ_OLD: prp + PAGE_VSZ_NEW]
assert tail == bytes(len(tail)), 'PAGE tail not zero'
for rva, w, txt in CAVE:
    assert pva + PAGE_VSZ_OLD <= rva and rva + 4 <= pva + PAGE_VSZ_NEW, hex(rva)

# гейт: .reloc не задевает правки и cave
touched = set(r for r, *_ in CODE) | set(r for r, *_ in CAVE)
for t, a in reloc_pages(g):
    for r in touched:
        assert not (a - 7 <= r <= a + 7), 'reloc at %x near %x' % (a, r)
print('reloc: no entries near patched words or cave')

for rva, w in CONTEXT:
    name, off = foff(g, rva)
    assert name == 'PAGE' and struct.unpack_from('<I', g, off)[0] == w, 'context mismatch at %x' % rva

for rva, oldw, neww, ot, nt in CODE:
    name, off = foff(g, rva)
    assert name == 'PAGE', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))
for rva, w, txt in CAVE:
    name, off = foff(g, rva, raw=True)
    assert name == 'PAGE' and struct.unpack_from('<I', g, off)[0] == 0
    assert dec(w, rva) == txt, 'cave %x: %08x decodes as %s, want %s' % (rva, w, dec(w, rva), txt)
    struct.pack_into('<I', h, off, w)
    print('CAVE RVA 0x%x file 0x%x: 00000000 -> %08x %s' % (rva, off, w, txt))
struct.pack_into('<I', h, phdr + 8, PAGE_VSZ_NEW)
print('PAGE VirtualSize hdr 0x%x: 0x%x -> 0x%x' % (phdr + 8, PAGE_VSZ_OLD, PAGE_VSZ_NEW))

c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1m sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
diff = [i for i in range(len(h)) if h[i] != g[i]]
words = sorted(set(i & ~3 for i in diff))
print('diff vs p1l (dword file offsets):', [hex(i) for i in words])
