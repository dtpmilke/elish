# -*- coding: utf-8 -*-
"""re6: дизассемблировать окрестности ключевых точек."""
import struct, pefile, sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BIN = "qcpep8250.v2a.unsigned.sys"
pe = pefile.PE(BIN)
data = open(BIN, "rb").read()
IMG = 0x140000000
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = False

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

def disasm(rva, size):
    off = rva2off(rva)
    code = data[off:off+size]
    for insn in md.disasm(code, rva + IMG):
        print("  0x%x: %-8s %s" % (insn.address - IMG, insn.mnemonic, insn.op_str))

if __name__ == "__main__":
    rva = int(sys.argv[1], 16)
    size = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x100
    disasm(rva, size)
