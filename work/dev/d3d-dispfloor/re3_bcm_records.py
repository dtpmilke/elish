# -*- coding: utf-8 -*-
"""re3: дамп BCM-записей qcpep и их соседей (по d3c REPORT §1.4)."""
import struct, pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

def u64(rva):
    o = rva2off(rva)
    return struct.unpack_from("<Q", data, o)[0]

def u32(rva):
    o = rva2off(rva)
    return struct.unpack_from("<I", data, o)[0]

def read_cstr(rva, maxlen=64):
    o = rva2off(rva)
    b = data[o:o+maxlen]
    e = b.find(b"\x00")
    if e < 0: e = maxlen
    return b[:e].decode("ascii", "replace")

# массив 0x1b0440: 25 указателей + NULL
print("== array @0x1b0440 ==")
for i in range(26):
    p = u64(0x1b0440 + 8*i)
    print("  [%2d] +0x%x -> 0x%x" % (i, 0x1b0440 + 8*i, p))
    if p == 0:
        break

# BCM-записи из d3c
bcms = {
    "ACV": 0x1b4c50, "ALC": 0x1a5af0, "MC0": 0x1b8490, "SH0": 0x1bb790,
    "MM0": 0x1b8e50, "MM1": 0x1a1940, "MM2": 0x1a9170,
}
print("\n== BCM records (full 0x80 bytes each) ==")
for name, rva in sorted(bcms.items(), key=lambda kv: kv[1]):
    print("\n-- %s @ 0x%x --" % (name, rva))
    # name-ptr first qword
    np = u64(rva)
    print("  +0x00 name-ptr = 0x%x -> %r" % (np, read_cstr(np) if np else None))
    for off in range(0, 0x80, 8):
        q = u64(rva + off)
        note = ""
        if off == 0:
            continue
        if 0x140000000 < q < 0x142000000:
            # может быть указателем
            try:
                s = read_cstr(q - 0x140000000)
                if s.isprintable() and len(s) > 1:
                    note = " -> str %r" % s
            except Exception:
                pass
        print("  +0x%02x: 0x%016x%s" % (off, q, note))

# размер записи: посмотрим границы между записями
print("\n== 0x60 dword around records ==")
for name, rva in sorted(bcms.items(), key=lambda kv: kv[1]):
    print("  %s +0x60 dword = 0x%x  +0x64 = 0x%x" % (name, u32(rva+0x60), u32(rva+0x64)))
