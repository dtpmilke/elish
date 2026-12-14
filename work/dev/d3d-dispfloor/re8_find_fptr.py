# -*- coding: utf-8 -*-
"""re8: поиск в не-exec секциях указателей на функции (VA 0x140xxxxxx)."""
import struct, pefile, sys

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

targets = {}
for a in sys.argv[1:]:
    r = int(a, 16)
    targets[IMG + r] = r

for s in pe.sections:
    if s.Characteristics & 0x20000000:
        continue  # skip exec
    va = s.VirtualAddress
    vs = s.Misc_VirtualSize
    rs = s.SizeOfRawData
    off = s.PointerToRawData
    raw = data[off:off+rs]
    for i in range(0, min(vs, rs) - 7, 8):
        q = struct.unpack_from("<Q", raw, i)[0]
        if q in targets:
            print("0x%x (sec %s): ptr -> 0x%x" % (va + i, s.Name.rstrip(b'\x00').decode(), targets[q]))
