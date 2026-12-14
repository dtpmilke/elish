# -*- coding: utf-8 -*-
"""re3b: дамп BCM-записей qcpep (VA -> RVA)."""
import struct, pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000

def va2rva(va):
    return va - IMG

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

def u64(rva):
    return struct.unpack_from("<Q", data, rva2off(rva))[0]

def u32(rva):
    return struct.unpack_from("<I", data, rva2off(rva))[0]

def read_cstr_rva(rva, maxlen=64):
    o = rva2off(rva)
    b = data[o:o+maxlen]
    e = b.find(b"\x00")
    if e < 0: e = maxlen
    return b[:e].decode("ascii", "replace")

def try_str(va):
    if IMG < va < IMG + 0x240000:
        try:
            s = read_cstr_rva(va2rva(va))
            if s.isprintable() and len(s) > 1:
                return s
        except Exception:
            pass
    return None

# массив 0x1b0440
print("== array @0x1b0440 (25+NULL) ==")
arr = []
for i in range(26):
    p = u64(0x1b0440 + 8*i)
    arr.append(p)
    if p == 0:
        break

# прочитать name-ptr каждого
for i, p in enumerate(arr):
    if p == 0:
        print("  [%2d] NULL" % i)
        continue
    rva = va2rva(p)
    np = u64(rva)
    nm = try_str(np) if np else None
    print("  [%2d] rec=0x%x name=0x%x %r" % (i, rva, np, nm))

bcms = {
    "ACV": 0x1b4c50, "ALC": 0x1a5af0, "MC0": 0x1b8490, "SH0": 0x1bb790,
    "MM0": 0x1b8e50, "MM1": 0x1a1940, "MM2": 0x1a9170,
}
print("\n== BCM records (display set, 0x80 bytes) ==")
for name, rva in sorted(bcms.items(), key=lambda kv: kv[1]):
    print("\n-- %s @ 0x%x --" % (name, rva))
    for off in range(0, 0x80, 8):
        q = u64(rva + off)
        note = ""
        s = try_str(q)
        if s:
            note = "  -> %r" % s
        elif q and (q & 0xffffffff00000000) == 0x140000000:
            note = "  (VA ptr)"
        print("  +0x%02x: 0x%016x%s" % (off, q, note))
