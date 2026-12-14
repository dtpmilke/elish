import struct
import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

SMMU_PATH = r"c:\elish-pc\work\dev\smmu-hupcf\qcsmmu8250-hupcf.unsigned.sys"
data = open(SMMU_PATH, "rb").read()
pe = pefile.PE(data=data, fast_load=False)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

def dis(start_rva, count):
    off = pe.get_offset_from_rva(start_rva)
    for i in range(count):
        rva = start_rva + i*4
        ins = list(md.disasm(data[off+i*4:off+i*4+4], rva))
        if ins:
            print(f"  {rva:#08x}: {ins[0].bytes.hex()}  {ins[0].mnemonic:<8} {ins[0].op_str}")
        else:
            w = struct.unpack_from("<I", data, off+i*4)[0]
            print(f"  {rva:#08x}: {w:#010x}  .word")

print("=== TCR IN 0x017188 (0x017434..0x0176c0 & 0x017b00..0x017b70) ===")
dis(0x017434, 95)
print("  ---")
dis(0x017ae0, 45)

print("\n=== 0x013348 ===")
dis(0x013348, 20)

print("\n=== 0x0265b4..0x0265e4 ===")
dis(0x0265b4, 15)

print("\n=== 0x033760..0x033820 (caller of 0x02bd28) ===")
dis(0x033760, 48)
