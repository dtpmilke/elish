# -*- coding: utf-8 -*-
"""re4: все строки в PPP-области (.text/.rdata 0x158000-0x160000) + вокруг PPP_DRV_BCM."""
import pefile

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

def dump_strings(rva0, rva1, minlen=6):
    off0 = rva2off(rva0)
    off1 = rva2off(rva1)
    blob = data[off0:off1]
    i = 0
    while i < len(blob):
        if 0x20 <= blob[i] < 0x7f:
            j = i
            while j < len(blob) and 0x20 <= blob[j] < 0x7f:
                j += 1
            if j - i >= minlen:
                print("  0x%x: %r" % (rva0 + i, blob[i:j].decode("ascii", "replace")))
            i = j
        else:
            i += 1

print("== strings 0x158000-0x160000 ==")
dump_strings(0x158000, 0x160000)
print("\n== strings around PPP_DRV_BCM (0x17e5c8) ==")
dump_strings(0x17e400, 0x17e700)
print("\n== strings around +RPMH_BCM (0x17eb38) ==")
dump_strings(0x17ea00, 0x17ec00)
