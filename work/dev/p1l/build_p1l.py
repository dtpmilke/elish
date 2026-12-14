import struct, hashlib, os
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
# build_p1l.py - p1l = p1k + картинка на K81 (проверено в ОЗУ: E1co/E1cp 2026-11-15, RESULT-E1aw.md «E1cp», пользователь: «чистая картинка»):
#  Дисплей (второй LM для dual DSI):
#   .data  0x1B6EE0 (16 б): таблица назначений SM8250 T=0x1B6EB0, idx1 n1: 0,0,0,0 -> 1,2,2,2 (CTL1/LM2/блок2/cap2; как у T@1b6710/1b6cd0)
#   .rdata 0x191A10 (4 б): INTF второго пути type 8 (b1da0): 0 -> 3
#  UBWC MDSS как в Android (MDSS+0x144=0x103E, +0x150=2):
#   .text 0xC9268: b.ne 0xc9274 -> nop  (c9130: полная ветка c9d58)
#   .text 0xAD590: b.ne 0xad59c -> nop  (ad4e0: копия гейта)
#   .text 0xCF30C: str w14,[x1,#0x30c] -> str w5,[x1,#0x30c]   (S+0x30c = 4, UBWC 4.0; w5=4 с cf018)
#   .text 0xCF310: str w5,[x1,#0x310]  -> str w15,[x1,#0x310]  (S+0x310 = 8, macrotile; w15=8 с cf0ec)
# Запуск из work/dev:  python -I p1l/build_p1l.py   (вход p1k/qcdxkm8250-s4a-p1k.unsigned.sys sha1 4db6951e...)
IN_SHA1 = '4db6951ec76dd68dc6ce4afb0a3eaccdd49f8c76'
CODE = [  # (rva, old_word, new_word, old_text, new_text)
    (0xC9268, 0x54000061, 0xD503201F, 'b.ne #0xc9274', 'nop '),
    (0xAD590, 0x54000061, 0xD503201F, 'b.ne #0xad59c', 'nop '),
    (0xCF30C, 0xB9030C2E, 0xB9030C25, 'str w14, [x1, #0x30c]', 'str w5, [x1, #0x30c]'),
    (0xCF310, 0xB9031025, 0xB903102F, 'str w5, [x1, #0x310]', 'str w15, [x1, #0x310]'),
]
DATA = [  # (rva, old_bytes, new_bytes, section)
    (0x1B6EE0, bytes(16), struct.pack('<4I', 1, 2, 2, 2), '.data'),
    (0x191A10, bytes(4), struct.pack('<I', 3), '.rdata'),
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

def sect(b, rva):
    pe = struct.unpack_from('<I', b, 0x3c)[0]
    n = struct.unpack_from('<H', b, pe + 6)[0]; o = struct.unpack_from('<H', b, pe + 20)[0]
    for i in range(n):
        s = pe + 24 + o + 40 * i
        name = b[s:s+8].rstrip(b'\0').decode()
        vsz, va, rsz, rp = struct.unpack_from('<IIII', b, s + 8)
        if va <= rva < va + min(vsz, rsz):
            return name, rp + rva - va
    raise ValueError(hex(rva))

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
def dec(w, rva):
    i = list(md.disasm(struct.pack('<I', w), rva))
    return ('%s %s' % (i[0].mnemonic, i[0].op_str)) if i else '??'

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1k', 'qcdxkm8250-s4a-p1k.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1l.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1k stored checksum', hex(st), 'calc', hex(c)); assert st == c
h = bytearray(g)
for rva, oldw, neww, ot, nt in CODE:
    name, off = sect(g, rva)
    assert name == '.text', (hex(rva), name)
    cur = struct.unpack_from('<I', g, off)[0]
    assert cur == oldw and dec(cur, rva) == ot, 'unexpected original at %x: %08x %s' % (rva, cur, dec(cur, rva))
    assert dec(neww, rva) == nt, 'new encoding at %x decodes as %s' % (rva, dec(neww, rva))
    struct.pack_into('<I', h, off, neww)
    print('CODE RVA 0x%x file 0x%x: %08x %s -> %08x %s' % (rva, off, oldw, ot, neww, nt))
for rva, ob, nb, sec in DATA:
    name, off = sect(g, rva)
    assert name == sec, (hex(rva), name)
    assert g[off:off+len(ob)] == ob, 'unexpected original data at %x: %s' % (rva, g[off:off+len(ob)].hex())
    h[off:off+len(nb)] = nb
    print('DATA RVA 0x%x (%s) file 0x%x: %s -> %s' % (rva, sec, off, ob.hex(), nb.hex()))
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1l sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
print('diff vs p1k offsets:', [hex(i) for i in range(len(h)) if h[i] != g[i]])
