#!/usr/bin/env python3
# Маппинг file_off 0x14ac58 на VA через секции PE + контекст таблицы вокруг
import struct
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
data = open(BIN, "rb").read()
e = struct.unpack("<I", data[0x3c:0x40])[0]
nsec = struct.unpack("<H", data[e+6:e+8])[0]
sec_off = e + 0x18 + struct.unpack("<H", data[e+0x14:e+0x16])[0]
secs = []
for i in range(nsec):
    o = sec_off + i*40
    name = data[o:o+8].rstrip(b"\0").decode("ascii","replace")
    vsize, va, rsize, roff = struct.unpack("<IIII", data[o+8:o+24])
    secs.append((name, va, vsize, roff, rsize))
    print(f"{name:8s} VA={hex(0x140000000+va)} raw={hex(roff)} size={hex(rsize)}")

FO = 0x14ac58
for name, va, vsize, roff, rsize in secs:
    if roff <= FO < roff + rsize:
        rva = va + (FO - roff)
        print(f"HIT: секция {name}, RVA={hex(rva)}, VA={hex(0x140000000+rva)}")

# контекст: 16 qword вокруг указателя
base = FO - 0x40
print("== qword контекст таблицы ==")
for k in range(17):
    off = base + k*8
    if off < 0: continue
    v = struct.unpack("<Q", data[off:off+8])[0]
    mark = " <== 2c9eb0" if off == FO else ""
    tag = ""
    for name, va, vsize, roff, rsize in secs:
        if name in (".text","PAGE"):
            if va <= v-0x140000000 < va+vsize: tag = f"-> {name}"
    print(f"  +{hex(off-FO):>5s} file {hex(off)}: {hex(v)} {tag}{mark}")
