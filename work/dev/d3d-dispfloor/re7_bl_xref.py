# -*- coding: utf-8 -*-
"""re7: найти BL-вызовы к целевым RVA (обратные xref по BL)."""
import struct, pefile, sys

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

exec_secs = []
for s in pe.sections:
    if s.Characteristics & 0x20000000:
        exec_secs.append((s.VirtualAddress, s.Misc_VirtualSize))

def sign_extend(val, bits):
    if val & (1 << (bits-1)):
        val -= (1 << bits)
    return val

def find_bl_to(target_rva):
    out = []
    for sec_rva, sec_va in exec_secs:
        off = rva2off(sec_rva)
        n = sec_va // 4
        for i in range(n):
            insn = struct.unpack_from("<I", data, off + 4*i)[0]
            # BL: 100101 imm26
            if (insn >> 26) == 0x25:
                imm26 = sign_extend(insn & 0x3ffffff, 26) << 2
                src = sec_rva + 4*i
                dst = src + imm26
                if dst == target_rva:
                    out.append(src)
    return out

if __name__ == "__main__":
    for a in sys.argv[1:]:
        t = int(a, 16)
        lst = find_bl_to(t)
        print("BL -> 0x%x: %d callers" % (t, len(lst)))
        for s in lst:
            print("   from 0x%x" % s)
