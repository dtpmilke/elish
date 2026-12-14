# -*- coding: utf-8 -*-
"""re9: все 25 BCM-записей: статические поля, сравнение с keepalive Linux."""
import struct, pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

def u64(rva):
    return struct.unpack_from("<Q", data, rva2off(rva))[0]

def u32(rva):
    return struct.unpack_from("<I", data, rva2off(rva))[0]

def read_cstr_va(va, maxlen=32):
    if not (IMG < va < IMG + 0x240000):
        return None
    o = rva2off(va - IMG)
    b = data[o:o+maxlen]
    e = b.find(b"\x00")
    return b[:e if e >= 0 else maxlen].decode("ascii", "replace")

arr = []
for i in range(26):
    p = u64(0x1b0440 + 8*i)
    if p == 0:
        break
    arr.append(p - IMG)

print("%-6s %-10s %5s %5s %5s %5s %5s %5s" % ("name", "rva", "+0x08", "+0x50", "+0x60", "+0x64", "+0x68", "+0x0c"))
for rva in arr:
    name = read_cstr_va(u64(rva))
    vals = [u32(rva+o) for o in (0x08, 0x50, 0x60, 0x64, 0x68, 0x0c)]
    # также +0x40/+0x48
    extra = [u32(rva+o) for o in (0x40, 0x48, 0x58, 0x5c)]
    print("%-6s 0x%-8x %5d %5d %5d %5d %5d %5d   extra=%s" % (name, rva, *vals, extra))

# также показать весь 0x80-байтовый блок ненулевых qword для 3 выборочно
print("\n== all nonzero qwords in each record ==")
for rva in arr:
    name = read_cstr_va(u64(rva))
    nz = []
    for off in range(0, 0x80, 8):
        q = u64(rva + off)
        if q and off != 0:
            nz.append("+0x%02x=0x%x" % (off, q))
    if nz:
        print("%-6s: %s" % (name, " ".join(nz)))
