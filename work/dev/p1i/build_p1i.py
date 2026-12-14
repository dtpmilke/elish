import struct, hashlib, sys, os
# build_p1i.py - p1i = p1h + ОДНА инструкция: RVA 0x2b5434 `mov w9,#0xb` (0x52800169) -> `mov w9,#0` (0x52800009).
# Эффект: финальная запись CP_PROTECT_CNTL (str w9,[x8,#0x213c] на 0x2b5440, регистр 0x84f) = 0 вместо 0xb.
# Основание: E1bv/E1bw (work/tasks/gpu-ring-probe-20261111/RESULT-E1aw.md): X=0 -> пользовательский батч проходит, X=0xb -> HANG_DETECT.
# Запуск из work/dev:  python p1i/build_p1i.py   (вход p1h/qcdxkm8250-s4a-p1h.unsigned.sys sha1 3efc8dc9...)
IN_SHA1 = '3efc8dc92e7e0918d9d78a54852cf943b559930d'
RVA = 0x2b5434
OLD = bytes.fromhex('69018052')   # mov w9,#0xb   = 0x52800169
NEW = bytes.fromhex('09008052')   # mov w9,#0     = 0x52800009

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
src = os.path.join(here, '..', 'p1h', 'qcdxkm8250-s4a-p1h.unsigned.sys')
dst = os.path.join(here, 'qcdxkm8250-s4a-p1i.unsigned.sys')
g = open(src, 'rb').read()
assert hashlib.sha1(g).hexdigest() == IN_SHA1, 'input sha1 mismatch'
c, ck = pe_checksum(g); st = struct.unpack_from('<I', g, ck)[0]
print('p1h stored checksum', hex(st), 'calc', hex(c)); assert st == c
off = rva2off(g, RVA)
print('RVA', hex(RVA), '-> file offset', hex(off), 'old bytes', g[off:off+4].hex())
assert g[off:off+4] == OLD, 'unexpected original instruction'
h = bytearray(g); h[off:off+4] = NEW
c2, ck = pe_checksum(bytes(h)); struct.pack_into('<I', h, ck, c2)
open(dst, 'wb').write(h)
print('p1i sha1', hashlib.sha1(h).hexdigest(), 'size', len(h), 'checksum', hex(c2))
print('diff vs p1h offsets:', [hex(i) for i in range(len(h)) if h[i] != g[i]])
