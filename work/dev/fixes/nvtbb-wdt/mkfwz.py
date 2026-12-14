#!/usr/bin/env python3
"""Пакует прошивки NT36523 в fwz.h: записи {u32 литералы, байты, u32 нули}, нулевые серии >= 32 байт.
usage: mkfwz.py fwz.h PAD fw1.bin [fw2.bin ...]   (PAD — добивка .sys до нужного размера, 0 = нет)"""
import struct, sys

dst, pad, srcs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]

def pack(d):
    out, i, lit = bytearray(), 0, 0
    while i < len(d):
        j = i
        while j < len(d) and d[j] == 0:
            j += 1
        if j - i >= 32 or j == len(d):
            out += struct.pack("<I", i - lit) + d[lit:i] + struct.pack("<I", j - i)
            lit = i = j
        else:
            i = j + 1 if j == i else j
    if lit < len(d):
        out += struct.pack("<I", len(d) - lit) + d[lit:] + struct.pack("<I", 0)
    return out

def body(b):
    return ",\n".join("  " + ", ".join("0x%02x" % x for x in b[k:k + 16]) for k in range(0, len(b), 16))

with open(dst, "w") as f:
    f.write("/* прошивки NT36523 из /vendor/firmware elish, RLE нулей: mkfwz.py */\n")
    for n, s in enumerate(srcs):
        d = open(s, "rb").read()
        z = pack(d)
        f.write("/* %s */\nstatic const unsigned char gNvtFwZ%d[%d] = {\n%s\n};\n" % (s.split("/")[-1], n, len(z), body(z)))
        print(s, len(d), "->", len(z))
    f.write("static const struct { const unsigned char *Z; unsigned long ZLen, Size; const char *Name; } gNvtFws[] = {\n")
    for n, s in enumerate(srcs):
        f.write('  { gNvtFwZ%d, sizeof(gNvtFwZ%d), %d, "%s" },\n' % (n, n, len(open(s, "rb").read()), s.split("/")[-1]))
    f.write("};\n")
    f.write("/* добивка до точного размера .sys (замена файла поверх кластеров) */\n")
    f.write("static const volatile unsigned char gSizePad[%d] = { 1 };\n" % max(pad, 1))
