# -*- coding: utf-8 -*-
"""re1: дамп строк вокруг RVA 0x156d08 (имена функций ICB) и 0x15bf60 (ICB Arb Log)."""
import struct, sys

BIN = "qcpep8250.v2a.unsigned.sys"
data = open(BIN, "rb").read()

# PE: найти смещения секций
import pefile
pe = pefile.PE(BIN)
def rva2off(rva):
    return pe.get_offset_from_rva(rva)

print("== sections ==")
for s in pe.sections:
    print(s.Name.rstrip(b"\x00").decode(), hex(s.VirtualAddress), hex(s.Misc_VirtualSize),
          "->", hex(s.PointerToRawData), hex(s.SizeOfRawData))

def dump_strings(rva, before=0x200, after=0x400):
    off = rva2off(rva - before)
    blob = data[off:off + before + after]
    i = 0
    base = rva - before
    while i < len(blob):
        if 0x20 <= blob[i] < 0x7f:
            j = i
            while j < len(blob) and 0x20 <= blob[j] < 0x7f:
                j += 1
            if j - i >= 4:
                s = blob[i:j].decode("ascii", "replace")
                print("  0x%x: %r" % (base + i, s))
            i = j
        else:
            i += 1

print("\n== strings around 0x156d08 (func names?) ==")
dump_strings(0x156d08, 0x400, 0x800)
print("\n== strings around 0x15bf60 (ICB Arb Log) ==")
dump_strings(0x15bf60, 0x200, 0x400)
