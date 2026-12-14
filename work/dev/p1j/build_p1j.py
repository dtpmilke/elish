import struct, hashlib, sys, os
# build_p1j.py - p1j = p1i + ОДНА инструкция: RVA 0x261820 `cbz w0,#0x261828` (0x34000040) -> `nop` (0xd503201f).
# Эффект: после чтения ACPI-свойства SupportsCacheCoherency всегда выполняется `str wzr,[x19,x21]` (0x261824): [A+0x4230]=0 => GPUMMUCAPS.CacheCoherent=0.
# Основание: E1cb (RESULT-E1aw.md): readback staging даёт устаревшие линии КЭША CPU (после вытеснения кэша — 0 несовпадений), т.е. CPU/GPU не когерентны, а драйвер заявляет когерентность.
# Запуск из work/dev:  python p1j/build_p1j.py   (вход p1i/qcdxkm8250-s4a-p1i.unsigned.sys sha1 7f168f05...)
IN_SHA1 = '7f168f051c360abbaca6fe2c06ff99142cc61776'
RVA = 0x261820
OLD = bytes.fromhex('40000034')   # cbz w0,#+8 = 0x34000040
NEW = bytes.fromhex('1f2003d5')   # nop        = 0xd503201f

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

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '..', 'p1i', 'qcdxkm8250-s4a-p1i.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1j.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1i stored checksum', hex(st), 'calc', hex(c)); assert st == c
off = rva2off(g, RVA)
print('RVA', hex(RVA), '-> file offset', hex(off), 'old bytes', g[off:off+4].hex())
assert g[off:off+4] == OLD, 'unexpected original instruction'
h = bytearray(g); h[off:off+4] = NEW
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1j sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
print('diff vs p1i offsets:', [hex(i) for i in range(len(h)) if h[i] != g[i]])
